from library import second
from node_id import bits, distance

# The lookup: how a node that knows a few hundred others finds the handful, out of millions, whose IDs are closest to some target. Everything the DHT does is this one procedure. Finding who shares a torrent is a lookup toward the torrent's info hash. Announcing is the same lookup, followed by a message to the nodes it found. Joining the network is a lookup toward our own ID.
#
# It starts with the closest nodes we already know, from the routing table, and asks them: which nodes do you know closest to this target? Each answers with 8 from its own table. Those go into one list, kept sorted by distance to the target, and we ask the closest ones we haven't asked yet, and so on. It works because of how every node's table is arranged: whoever we ask, they know their own surroundings far better than we do, so a node at some distance from the target can name nodes at half that distance or less. Each round of answers cuts the remaining distance at least in half, and it takes about twenty halvings to get from anywhere to a particular one in a million. With several answers arriving per round, each naming 8 nodes, a real lookup usually takes fewer.
#
# Nobody is in charge of any of this. The node doing the lookup keeps the list and does all the asking, which is why it's called an iterative lookup: the nodes it asks only answer from their own tables, and never pass the question along. Several questions are out at once, so one slow or dead node costs little: after a second without an answer we stop waiting on it and ask another, while still accepting its answer if it comes.
#
# The lookup ends when the 8 closest nodes we've found have all answered, since then nobody closer exists that any of them know of. Those 8 are the result. For get_peers, any peers the nodes named along the way are the other result.
#
# Like the routing table, this file sends nothing and reads no clock. The node asks it who to query next, sends those queries, and tells it what came back. libtorrent's version is src/kademlia/traversal_algorithm.cpp, with find_data.cpp and get_peers.cpp built on it.

k = 8#how many closest nodes a lookup is looking for
alpha = 5#how many queries a lookup keeps out at once; the Kademlia paper calls this α and proposed 3, and libtorrent's default is 5, its setting dht_search_branching
patience = 1*second#how long a query can go unanswered before the lookup stops counting it against alpha and asks another node in its place
most = 100#how many nodes a lookup keeps in its list, as in libtorrent; ones farther than the closest hundred will never be asked
farthest = 1 << bits#a number larger than any distance, for sorting a node whose ID we don't know yet to the end of the list

class Candidate:#one node in a lookup's list

	def __init__(self, number, address, router, step):
		self.id = number#its ID, or None for a bootstrap host we know only by address until it answers
		self.address = address
		self.router = router#true for a bootstrap host, which we ask for nodes but never count as one of the closest
		self.state = 'new'#'new' until we query it, then 'asked', then 'answered' or 'failed'
		self.sent = None#when we queried it
		self.step = step#how many answers led to this node: 0 for a node we started with, from our own table, 1 for a node one of those named, and so on
		self.token = None#the token it gave us in a get_peers reply, which we need to announce to it

class Lookup:

	def __init__(self, target, method, own, now):
		self.target = target#the ID we're looking for the closest nodes to
		self.method = method#the query this lookup sends: 'find_node' when we only want nodes, 'get_peers' when the target is a torrent
		self.own = own#our own ID, which other nodes may name back to us, and which we never query
		self.candidates = []#every node we've heard of in this lookup, closest to the target first
		self.peers = set()#for get_peers, the addresses of peers found so far; a set holds each thing once however many times it's added
		self.started = now
		self.done = False
		self.announce = None#set by the node when this lookup should end in an announce: a pair of the port to announce and whether to ask for the implied port instead
		self.why = ''#a few words for whoever's watching about what this lookup is for, like 'bootstrap'

	def rank(self, candidate):#what the list is sorted by: distance from the target, with nodes of unknown ID last
		if candidate.id is None: return farthest
		return distance(candidate.id, self.target)

	def add(self, number, address, router=False, step=0):#put a node we've heard of in the list, unless it's us or already there
		if number == self.own: return
		for candidate in self.candidates:
			if candidate.address == address: return
			if number is not None and candidate.id == number: return
		self.candidates.append(Candidate(number, address, router, step))
		self.candidates.sort(key=self.rank)#sort by what rank returns for each
		while len(self.candidates) > most and self.candidates[-1].state == 'new': self.candidates.pop()#past the limit, forget the farthest, though never one we've already asked

	def next(self, now):#the candidates to query right now, already marked as asked; also where the lookup notices it's finished
		asking = [candidate for candidate in self.candidates if candidate.state == 'asked']
		limit = alpha + len([candidate for candidate in asking if now - candidate.sent >= patience])#each query we've lost patience with makes room for one more
		answered = 0#how many of the closest have answered, counting from the front of the list
		out = 0#how many queries are out among the nodes we walk past
		send = []
		for candidate in self.candidates:#closest first
			if answered >= k or out >= limit: break#stop walking once the 8 closest are accounted for, or enough queries are out
			if candidate.state == 'answered':
				if not candidate.router: answered += 1
			elif candidate.state == 'asked':
				out += 1
			elif candidate.state == 'new':
				candidate.state = 'asked'
				candidate.sent = now
				out += 1
				send.append(candidate)
		if answered >= k and out == 0: self.done = True#the 8 closest nodes we know of have all answered, and nothing closer is pending
		if not asking and not send: self.done = True#or nothing is out and there's nobody left to ask: a small network, or a dead end
		return send

	def find(self, address):#the candidate at an address, or None
		for candidate in self.candidates:
			if candidate.address == address: return candidate
		return None

	def replied(self, address, number, nodes, token, peers):#a node answered our query: number is its ID, nodes the ones it named as pairs of ID and address, token and peers what a get_peers reply may hold
		candidate = self.find(address)
		if candidate is None or candidate.state != 'asked': return
		if any(other.id == number for other in self.candidates if other is not candidate):#the ID it answers with is one another candidate already has: the same node reached at a second address, or a node claiming someone else's ID, and either way it's counted once
			candidate.state = 'failed'
			return
		candidate.state = 'answered'
		candidate.id = number#now we know a bootstrap host's ID, and for anyone else, the ID they really have
		candidate.token = token
		self.candidates.sort(key=self.rank)
		for found, where in nodes: self.add(found, where, False, candidate.step + 1)#the heart of it: every answer adds closer nodes to ask
		for peer in peers: self.peers.add(peer)

	def failed(self, address):#a node didn't answer in time, or answered with an error
		candidate = self.find(address)
		if candidate is not None and candidate.state == 'asked': candidate.state = 'failed'

	def closest(self):#the result: the k closest nodes that answered, closest first
		return [candidate for candidate in self.candidates if candidate.state == 'answered' and not candidate.router][:k]
