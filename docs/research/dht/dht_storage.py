from library import random_bytes, random_sample, sha1, ip_to_bytes, is_ipv6, minute
from node_id import id_to_bytes

# What a node keeps for others: the peers that have announced themselves for torrents near its ID, and the tokens that decide who may announce.
#
# The whole purpose of the DHT is this small table, spread across the network. A peer sharing a torrent announces to the 8 nodes closest to the torrent's info hash, and each stores the peer's address under that info hash. A peer looking for the torrent finds its way to the same 8 nodes, since everyone measures distance the same way, and asks them. Each node holds only the torrents that happen to fall near its own ID, a few out of millions, and nothing about what any of them are: an info hash is 20 bytes, and the addresses under it are all the node knows.
#
# Stored peers expire. A peer that's still sharing announces again every half hour or so, and one that has left simply stops, and its address goes away on its own. Nothing ever has to be deleted by request, which is good, because there'd be no way to know who was entitled to ask.
#
# Tokens answer a different problem: with UDP, the return address on a packet is whatever the sender wrote, so without a check, anyone could announce someone else's address as a peer for a torrent, and aim that torrent's traffic at them. So a node accepts an announce only with a token it handed out, in a get_peers reply, to that same IP address a few minutes before. A sender who forged its address never saw the reply, and has no token. The node doesn't remember the tokens it gives out: a token is a hash of the asker's IP address, the info hash, and a secret only this node knows, so it can be recomputed and compared when it comes back. libtorrent's versions are src/kademlia/dht_storage.cpp for the peers, and generate_token and verify_token in node.cpp.

secret_life = 5*minute#how often the secret changes; a token is honored through the secret after the one that made it, so for 5 to 10 minutes, as BEP 5 describes
token_size = 4#bytes of the hash a token keeps, as in libtorrent; a forger guessing blind is right once in four billion tries
peer_life = 45*minute#how long an announced peer is kept without announcing again, as in libtorrent, which takes a 30 minute announce interval and half again as much
most_torrents = 2000#how many info hashes this node will hold peers for, libtorrent's dht_max_torrents
most_peers = 500#how many peers it will hold for any one of them, libtorrent's dht_max_peers
most_named = 100#how many peers one reply names, libtorrent's dht_max_peers_reply; libtorrent names a quarter as many on IPv6, where each address is three times the size

class Tokens:

	def __init__(self, now):
		self.secret = random_bytes(20)#the current secret, which new tokens are made with
		self.previous = random_bytes(20)#the one before it, still honored
		self.changed = now

	def rotate(self, now):#called often; every 5 minutes it retires the current secret to previous and makes a new one, so any token dies within 10 minutes of being issued
		if now - self.changed < secret_life: return
		self.previous = self.secret if now - self.changed < 2*secret_life else random_bytes(20)#if this is the first call in a long while, as when a laptop wakes from sleep, the old secret is past due as well, and both are replaced
		self.secret = random_bytes(20)
		self.changed = now

	def compute(self, ip, info_hash, secret):#the token for an IP address and an info hash under one secret: the first 4 bytes of the SHA-1 of all three run together. The port is left out on purpose, since a home router may send a node's next packet from a different one
		return sha1(ip_to_bytes(ip) + secret + id_to_bytes(info_hash))[:token_size]

	def make(self, ip, info_hash):#the token to hand a node that just asked us for this info hash's peers
		return self.compute(ip, info_hash, self.secret)

	def check(self, token, ip, info_hash):#true when a token presented with an announce is one we'd have given this IP address for this info hash, under either secret
		return token in (self.compute(ip, info_hash, self.secret), self.compute(ip, info_hash, self.previous))

class Peers:

	def __init__(self):
		self.torrents = {}#a dictionary from info hash to a dictionary from peer address to when it last announced

	def add(self, info_hash, address, now):#a peer announced: store it, or note that it's still there
		if info_hash not in self.torrents:
			if len(self.torrents) >= most_torrents:#full: make room by forgetting the torrent with the fewest peers, the one least will miss
				del self.torrents[min(self.torrents, key=lambda held: len(self.torrents[held]))]
			self.torrents[info_hash] = {}
		peers = self.torrents[info_hash]
		if address not in peers and len(peers) >= most_peers:#full for this torrent: the peer that announced longest ago makes way
			del peers[min(peers, key=lambda held: peers[held])]
		peers[address] = now

	def get(self, info_hash, v6):#up to a reply's worth of the peers stored for an info hash, a random sample so that every peer gets named to someone, as a list of addresses; v6 picks which family, and a quarter as many on IPv6
		peers = [address for address in self.torrents.get(info_hash, {}) if is_ipv6(address[0]) == v6]#.get with a second argument gives that instead of None when the key is missing, here an empty dictionary
		return random_sample(peers, most_named//4 if v6 else most_named)

	def expire(self, now):#forget every peer that hasn't announced in 45 minutes, and every torrent left with none
		for info_hash in list(self.torrents):#list() copies the keys first, since Python won't let a dictionary change while a loop is walking it
			peers = self.torrents[info_hash]
			for address in list(peers):
				if now - peers[address] >= peer_life: del peers[address]
			if not peers: del self.torrents[info_hash]#an empty dictionary counts as false

	def count(self):#how many torrents, and how many peers in all, as a pair
		return len(self.torrents), sum(len(peers) for peers in self.torrents.values())
