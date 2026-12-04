import msg
from library import second, minute, is_ipv6, is_local_ip
from node_id import random_id_near, secure_id, verify_id, id_to_bytes
from routing_table import RoutingTable, k
from rpc_manager import RpcManager
from traversal_algorithm import Lookup
from dht_storage import Tokens, Peers
from dos_blocker import DosBlocker

# The node: one participant in the DHT, made of the parts in the other files. It has an ID, a routing table of the nodes it knows, a list of the questions it's waiting on, the lookups it has under way, and the peers and tokens it keeps for others.
#
# A node does two jobs at once, and they share everything. It answers: any node may ask it who it knows near some ID, or who's sharing some torrent, and it replies from its table and its store. And it asks: to join, to keep its table fresh, and to find or announce a torrent for whoever is running it. Every exchange in either direction also teaches it about a node that's alive right now, which is how the routing table stays current without anyone maintaining it.
#
# The node never touches the network or the clock. It has two entrances: receive, called with each packet that arrives, and tick, called a few times a second. Both are told the time, and both return the packets the node wants sent, as a list of pairs of bytes and address. A program that owns a real UDP socket calls them in a loop, in dht.py, and so does the program that runs hundreds of nodes in memory with a made-up clock, in simulate.py, and the node can't tell the difference.
#
# A node speaks one family of IP address. A computer with both IPv4 and IPv6 runs two nodes, each with its own table, and they are two separate DHTs that share only their info hashes: BEP 32. Each node knows the other as its sibling, so that when a query arrives over IPv4 wanting IPv6 nodes, it has a table to answer from.
#
# libtorrent's version is src/kademlia/node.cpp, where node::incoming_request is this file's on_query, and node::tick its tick.

bootstrap_every = 30*second#while the table is empty, how often to try the bootstrap hosts again
refresh_every = 5*second#how often to check on one node in the table, as in libtorrent
shallow = 4#a table with fewer buckets than this hasn't met enough nodes yet, and
look_again = 10*minute#while that's so, this is how often to look up our own ID again; both numbers are libtorrent's
votes_needed = 5#how many other nodes must agree on what our public address is before we believe it

class Node:

	def __init__(self, own, v6, routers, now, watch=None):
		self.id = own#our ID, as a number; it starts out random, and changes once we learn our public address
		self.v6 = v6#true for the IPv6 node, false for the IPv4 one
		self.routers = routers#the bootstrap hosts, as a list of addresses: nodes at well-known names whose only job is to introduce newcomers; we ask them for nodes and never put them in the table
		self.sibling = None#the node for the other family, when there is one
		self.read_only = False#true for a node that only asks: it marks its queries read-only, BEP 43, so no one adds it to their table, and it answers no queries. A node that will be gone in a few seconds, as when dht.py runs a single lookup and exits, should be one, since a place in someone's table would only be a dead end for whoever they named it to
		self.table = RoutingTable(own, now)
		self.rpc = RpcManager()
		self.tokens = Tokens(now)
		self.peers = Peers()
		self.blocker = DosBlocker()
		self.lookups = []#the lookups under way
		self.remembered = []#nodes saved from the last time this program ran, as pairs of ID and address, for the first lookup to start from
		self.outbox = []#packets waiting to be handed back to the caller, as pairs of bytes and address
		self.votes = {}#what other nodes say our public address is: a dictionary from the IP address of each node that told us to the IP address it saw
		self.external = None#our public IP address, once enough nodes agree
		self.bootstrapped = None#when we last started a bootstrap
		self.refreshed = now#when we last did the upkeep in refresh
		self.watch = watch or (lambda name, **details: None)#a function the caller gives us to be told what's happening, called with an event's name and its details; with none given, a function that does nothing. The node works the same either way, and dht.py uses this to print

	# The two entrances.

	def receive(self, data, address, now):#a packet arrived; returns the packets to send in response
		if not self.blocker.allow(address[0], now): return []#from an address that's sending far too much: dropped before we spend anything on reading it
		try: message = msg.read(data)
		except msg.Malformed as problem:#not a proper message: if it was at least recognizably a query, say so to the sender, and otherwise say nothing
			self.watch('malformed', address=address, problem=str(problem))#str() of an error is its sentence
			if problem.transaction is not None: self.send(msg.error(problem.transaction, problem.code, str(problem)), address)
			return self.flush()
		if message.id == self.id:#a message with our own ID: nothing to answer and nothing to learn, whether it's someone pretending or our own packet come back to us
			if message.kind == 'q':#our own query, in fact, if it matches one we're waiting on at the address it came from: another node gave us our own address as someone to ask, as happens after a restart, when others still list this address under the ID we had before. Stop waiting on it now, rather than for 15 seconds
				asked = self.rpc.answered(message.transaction, address)
				if asked and asked.lookup: asked.lookup.failed(address)
			return self.flush()
		if message.kind == 'q': self.on_query(message, address, now)
		elif message.kind == 'r': self.on_reply(message, address, now)
		else: self.on_error(message, address, now)
		return self.flush()

	def tick(self, now):#called regularly, whether or not anything arrived; everything the node does on its own initiative starts here
		for asked in self.rpc.expired(now):#queries that have gone 15 seconds unanswered
			self.watch('timeout', address=asked.address, method=asked.method, lookup=asked.lookup)
			if asked.id is not None:
				again = self.table.failed(asked.id, now)#the table counts it, and may ask for one more try before giving the node's place away
				if again: self.ping(again, now)
			if asked.lookup: asked.lookup.failed(asked.address)
		self.tokens.rotate(now)
		self.peers.expire(now)
		if self.table.size() == 0 and not self.lookups and (self.bootstrapped is None or now - self.bootstrapped >= bootstrap_every): self.bootstrap(now)#we know nobody: go meet some nodes
		if now - self.refreshed >= refresh_every:#every 5 seconds, a little upkeep
			self.refreshed = now
			self.refresh(now)
		for lookup in list(self.lookups): self.step(lookup, now)#list() copies the list, since step removes a finished lookup from it
		return self.flush()

	# Answering.

	def on_query(self, message, address, now):#another node asked us something
		if self.read_only: return#a read-only node doesn't answer
		self.watch('query', address=address, id=message.id, method=message.method, target=message.target)
		if not message.read_only and self.table.queried(message.id, address, now) and not self.rpc.asking(address): self.ask(address, 'ping', {}, message.id, None, now)#a node we don't know and could use: its query proves nothing, but if it answers a ping of ours, it's in. A node that says it's read-only, BEP 43, is telling us it can't answer, as a phone on a mobile network can't, so we answer its question and leave it out of the table
		if message.method == 'ping':#are you there? yes
			self.answer(message, address, {})
		elif message.method == 'find_node':#which nodes do you know closest to this ID? the 8 closest in our table
			self.answer(message, address, self.nodes_near(message.target, message.want, now))
		elif message.method == 'get_peers':#who is sharing this torrent? any peers we hold for it, the 8 closest nodes either way, so the asker can keep going, and a token it can announce with
			values = self.nodes_near(message.target, message.want, now)
			found = self.peers.get(message.target, self.v6)
			if found: values[b'values'] = msg.pack_peers(found)
			values[b'token'] = self.tokens.make(address[0], message.target)
			self.answer(message, address, values)
		elif message.method == 'announce_peer':#I am sharing this torrent: store the sender's address as a peer, if it shows a token we gave it
			if not self.tokens.check(message.token, address[0], message.target):
				self.send(msg.error(message.transaction, 203, 'bad token'), address)
				return
			port = address[1] if message.implied_port else message.port#the port the packet came from, or the one the message names
			self.peers.add(message.target, (address[0], port), now)#the IP address is always the one the packet came from, never one the message could claim
			self.watch('stored', info_hash=message.target, peer=(address[0], port))
			self.answer(message, address, {})
		else:
			self.send(msg.error(message.transaction, 204, 'method unknown'), address)

	def answer(self, message, address, values):#send a reply to a query
		self.send(msg.reply(message.transaction, self.id, values, address), address)

	def nodes_near(self, target, want, now):#the part of a reply that names the 8 nodes we know closest to a target: under the key nodes for IPv4, nodes6 for IPv6, from whichever tables the asker wants, or by default the family it asked over
		if want is None: want = ['n6' if self.v6 else 'n4']
		values = {}
		for node in (self, self.sibling):
			if node is None: continue#no sibling; continue skips to the next turn of the loop
			if ('n6' if node.v6 else 'n4') in want: values[b'nodes6' if node.v6 else b'nodes'] = msg.pack_nodes(node.table.closest(target, k, now))
		return values

	# Asking.

	def ask(self, address, method, arguments, number, lookup, now):#send a query, and write it down so its reply will be recognized; number is the ID we expect at that address, if we know it
		asked = self.rpc.ask(address, method, number, lookup, now)
		self.watch('ask', address=address, method=method, lookup=lookup)
		self.send(msg.query(asked.transaction, method, self.id, arguments, self.read_only), address)

	def ping(self, contact, now):#ping a node in our table, unless a query to it is already out
		if not self.rpc.asking(contact.address): self.ask(contact.address, 'ping', {}, contact.id, None, now)

	def on_reply(self, message, address, now):#a reply arrived
		asked = self.rpc.answered(message.transaction, address)
		if asked is None: return#it answers nothing we asked: dropped, unread
		self.watch('reply', address=address, id=message.id, method=asked.method, lookup=asked.lookup)
		if address not in self.routers:
			wanted = self.table.replied(message.id, address, now)#the node is alive and at this address, the one fact that earns a place in the table
			if wanted: self.ping(wanted, now)#the table would like to know whether an older node is still there
		if message.ip is not None: self.vote(address[0], message.ip[0], now)
		if asked.lookup:
			named = message.nodes6 if self.v6 else message.nodes
			nodes = [(number, where) for number, where in (named or []) if self.believable(where[0], address[0])]#named or [] is an empty list when the reply named no nodes
			peers = [peer for peer in (message.peers or []) if self.believable(peer[0], address[0])]
			asked.lookup.replied(address, message.id, nodes, message.token, peers)
			self.watch('step', lookup=asked.lookup, address=address, id=message.id, named=len(nodes), peers=len(peers))
			self.step(asked.lookup, now)#the answer may have named closer nodes: ask them now, without waiting for the next tick
		elif asked.method == 'find_node':#an answer to upkeep's question, outside any lookup: ping each node it names that the table has a use for, and the ones that answer are in
			for number, where in (message.nodes6 if self.v6 else message.nodes) or []:
				if self.believable(where[0], address[0]) and self.table.wanted(number, where[0], now) and not self.rpc.asking(where): self.ask(where, 'ping', {}, number, None, now)

	def on_error(self, message, address, now):#a node refused a query of ours
		asked = self.rpc.answered(message.transaction, address)
		if asked is None: return
		self.watch('refused', address=address, method=asked.method, code=message.code, text=message.text)
		if asked.lookup: asked.lookup.failed(address)

	def believable(self, ip, teller):#whether to act on an address another node told us about: it must be in our family, and an address that only works on a local network is believed only from a node that's on a local network itself, since on the internet such an address leads nowhere, or to some unrelated machine on our own network
		if is_ipv6(ip) != self.v6: return False
		return is_local_ip(teller) or not is_local_ip(ip)

	# Lookups.

	def start(self, target, method, why, now):#begin a lookup toward a target, from the closest nodes in our table, and return it
		lookup = Lookup(target, method, self.id, now)
		lookup.why = why
		for contact in self.table.closest(target, k, now): lookup.add(contact.id, contact.address)
		if len(lookup.candidates) < k:#we know too few nodes to start from, as when we've just started: begin with the nodes we knew last time, if there are any. They're only candidates to ask, and get into the table the way any node does, by answering
			for number, address in self.remembered: lookup.add(number, address)
			self.remembered = []#used once; if none of them answer, the next try goes to the bootstrap hosts
		if len(lookup.candidates) < k:#still too few: include the bootstrap hosts
			for address in self.routers: lookup.add(None, address, True)
		self.lookups.append(lookup)
		self.watch('lookup', lookup=lookup)
		return lookup

	def step(self, lookup, now):#move a lookup along: send the queries it's ready to send, and wrap it up if it's finished
		if lookup not in self.lookups: return
		for candidate in lookup.next(now):
			arguments = {b'target' if lookup.method == 'find_node' else b'info_hash': id_to_bytes(lookup.target), b'want': [b'n6' if self.v6 else b'n4']}#find_node calls the ID it's asking about target, and get_peers calls it info_hash
			self.ask(candidate.address, lookup.method, arguments, candidate.id, lookup, now)
		if not lookup.done: return
		self.lookups.remove(lookup)
		if lookup.announce:#this lookup was the first half of an announce: now tell the closest nodes we're a peer, each with the token it gave us
			port, implied = lookup.announce
			for candidate in lookup.closest():
				if candidate.token is None: continue
				arguments = {b'info_hash': id_to_bytes(lookup.target), b'port': port, b'token': candidate.token, b'implied_port': 1 if implied else 0}
				self.ask(candidate.address, 'announce_peer', arguments, candidate.id, None, now)
		self.watch('found', lookup=lookup)

	def refresh(self, now):#upkeep, one small step each time it's called: this is what keeps the table full of nodes that are really there. libtorrent does the same in node::tick and send_single_refresh
		if len(self.table.buckets) < shallow and now - self.bootstrapped >= look_again and not self.lookups:#a small table: every 10 minutes, look ourselves up again
			self.bootstrap(now)
			return
		contact = self.table.next_refresh(now)#the node we've gone longest without checking on
		if contact is None or self.rpc.asking(contact.address): return
		if self.table.full(contact.id):#its bucket has all the nodes it can hold, so just find out whether this one is still there
			self.ask(contact.address, 'ping', {}, contact.id, None, now)
		else:#its bucket has room, so ask it for nodes with IDs in that bucket's range, which also finds out whether it's still there; libtorrent sends get_peers here where we send find_node, and either is answered with nodes
			target = random_id_near(self.id, self.table.index_of(contact.id))
			self.ask(contact.address, 'find_node', {b'target': id_to_bytes(target), b'want': [b'n6' if self.v6 else b'n4']}, contact.id, None, now)

	def bootstrap(self, now):#join the network: look up our own ID. The answers fill our table with nodes at every distance on the way in, and the nodes closest to us, the ones we most need to know, are where the lookup ends
		self.bootstrapped = now
		return self.start(self.id, 'find_node', 'bootstrap', now)

	def find_node(self, target, now):#find the nodes closest to any ID; the result is the returned lookup's closest(), once its done is true
		return self.start(target, 'find_node', 'find node', now)

	def get_peers(self, info_hash, now):#find peers sharing a torrent; they collect in the returned lookup's peers
		return self.start(info_hash, 'get_peers', 'get peers', now)

	def announce(self, info_hash, port, implied, now):#find the nodes closest to a torrent and tell them we're a peer for it on this port, or if implied is true, on whatever port they see our packets come from
		lookup = self.start(info_hash, 'get_peers', 'announce', now)
		lookup.announce = (port, implied)
		return lookup

	def remember(self):#the nodes worth saving for next time: every one in the table that isn't bad, as pairs of ID and address
		return [(contact.id, contact.address) for contact in self.table.contacts() if contact.failures == 0]

	# Our own address and ID.

	def vote(self, teller, ip, now):#a node told us what IP address it saw our query come from. One node's word isn't enough, since it could be wrong or lying, so each node gets one vote, and we act when enough agree
		if is_ipv6(ip) != self.v6: return
		if len(self.votes) >= 1000: self.votes.clear()#enough history; start the count over
		self.votes[teller] = ip
		count = len([vote for vote in self.votes.values() if vote == ip])
		if count < votes_needed or ip == self.external: return
		self.external = ip
		self.watch('external', ip=ip)
		if verify_id(self.id, ip): return#our ID already suits this address; a local address suits any ID
		self.change_id(secure_id(ip), now)

	def change_id(self, new, now):#take a new ID: the table is arranged around our ID, so build a new one around the new ID from the nodes we know, and look ourselves up again to meet our new neighbors
		self.watch('id', old=self.id, new=new)
		known = self.table.contacts()
		self.id = new
		self.table = RoutingTable(new, now)
		for contact in known: self.table.replied(contact.id, contact.address, now)
		for lookup in self.lookups: lookup.own = new
		self.bootstrap(now)

	# Handing packets back.

	def send(self, data, address):#queue a packet for the caller to send
		self.outbox.append((data, address))

	def flush(self):#give the caller the queued packets, and start a new empty queue
		packets = self.outbox
		self.outbox = []
		return packets
