from library import minute, is_local_ip, network_of
from node_id import bits, distance, shared_prefix, verify_id

# The routing table: the nodes this node knows, arranged so that it knows many near its own ID and a few everywhere else.
#
# No node can know the whole network, which is millions of nodes that come and go. Kademlia's answer is to sort the nodes we meet by how many leading bits their ID shares with ours, and keep only a few of each kind. Bucket 0 holds nodes whose first bit differs from ours: half of the whole network qualifies, and we keep a small sample. Bucket 1 holds nodes that match our first bit and differ at the second: a quarter of the network, and again a sample. Each bucket covers half as much of the network as the one before, at half the distance, so the table is sparse far away and complete nearby: past some depth so few nodes exist that we know every one. That is enough to reach any ID in a few steps, because whichever node we ask is the same kind of expert about its own neighborhood.
#
# The sample is k nodes, and in the mainline DHT k is 8. BEP 5 gives every bucket 8. The implementations that carry the network today, libtorrent and the library inside Transmission, give the four farthest buckets more: 128, 64, 32, and 16, then 8 from there on. Those four buckets cover fifteen sixteenths of the network, so knowing more nodes there means a lookup's first step lands closer and the whole lookup takes fewer steps. This table does the same. In a network of a million nodes, halving a million until fewer than 8 remain fills the first 17 buckets, 240 nodes in the four big ones and 8 in each of the next 13, and the few buckets after them hold what's left: around 360 nodes in all, to find any one of a million.
#
# The table starts as one bucket holding everyone. When it fills, it splits: nodes that differ from us at the bucket's bit stay, and nodes that match us one bit further move to a new last bucket. Only the last bucket ever splits, since it is the one whose range contains our own ID, so buckets appear only as deep as there are nodes to fill them. BEP 5 describes this as splitting ranges of the ID space; counting shared leading bits is the same thing, and it is how libtorrent's table works, in src/kademlia/routing_table.cpp.
#
# A full bucket that can't split keeps the nodes it has, with the one exception may_split's rule brings with it. The Kademlia paper measured that a node that has been online a long time is the most likely to stay online, so an old node that still answers is worth more than a new one, and a stranger can't push good nodes out of the table by showing up with many new ones. A newcomer waits in the bucket's replacement list until one of the bucket's nodes stops answering.
#
# Not every node tells the truth about its ID, and the table's one defense is in may_split below, where the reason is given.
#
# A table also has to be kept up, since nodes leave without saying so. Every few seconds the node asks next_refresh for the node it has gone longest without checking, and sends it a query. A node that answers stays good; one that doesn't is on its way out; and when the query is a find_node, the answer names more nodes for buckets that have room.
#
# Nothing in this file sends a message or reads the clock. The node tells the table what happened and when: this node answered us, this node asked us something, this node didn't answer. Where the table wants something done, a node pinged to see if it's still there, it hands that node back and the caller does the sending.

k = 8#how many nodes an ordinary bucket holds, and how many nodes a reply names, the mainline DHT's number; the Kademlia paper proposed 20
far_buckets = [16*k, 8*k, 4*k, 2*k]#the sizes of buckets 0 through 3, the four farthest: 128, 64, 32, and 16, as in libtorrent, whose setting for this is dht_extended_routing_table, on by default
good_for = 15*minute#how long after we last heard from a node we still count it as good
bad_after = 2#how many of our queries in a row a node must leave unanswered before it's bad

class Contact:#one node we know: a class in Python is a kind of object, and this one just holds a few named values that belong together

	def __init__(self, number, address, now):#Python runs __init__ when a Contact is made, and self is the new object; a contact is only ever made when a node has answered a query of ours, at the time now
		self.id = number#its ID, as a number
		self.address = address#where to send it messages, a pair of IP address as text and port
		self.replied = now#when it last answered one of our queries
		self.queried = None#when it last sent us a query of its own, or None, Python's value for nothing, if it never has
		self.failures = 0#how many of our queries in a row it has left unanswered
		self.verified = verify_id(number, address[0])#whether its ID is one BEP 42 allows a node at its IP address to have; nodes on a local network always pass
		self.asked = None#when the upkeep in next_refresh below last picked this node to be sent a query, or None if it never has

	def seen(self):#when we last heard from this node at all, an answer or a query, whichever is later
		if self.queried is None: return self.replied
		return max(self.replied, self.queried)

	def state(self, now):#BEP 5's three states: bad when it has stopped answering, good when we've heard from it in the last 15 minutes, and questionable in between, when it's merely been quiet
		if self.failures >= bad_after: return 'bad'
		if now - self.seen() < good_for: return 'good'#a query from a node only counts once the node has answered us at least once, and every contact here has
		return 'questionable'

class Bucket:#the nodes we keep that share one particular number of leading bits with our own ID

	def __init__(self, number):
		self.number = number#which bucket this is: how many leading bits its nodes share with our ID
		self.limit = far_buckets[number] if number < len(far_buckets) else k#how many nodes it holds: more in the four farthest buckets, 8 in the rest; Python writes a choice between two values as a if condition else b
		self.nodes = []#up to limit contacts, the ones we route through and tell others about
		self.replacements = []#up to k more that answered us when the bucket was full, waiting for a place, the most recently heard from at the end

class RoutingTable:

	def __init__(self, own, now):
		self.own = own#our own ID, which the whole table is arranged around
		self.buckets = [Bucket(0)]#bucket 0 first; the last bucket in the list also holds every node closer than that, until it splits

	def index_of(self, number):#which bucket an ID belongs in: the one numbered by how many leading bits it shares with ours, or the last bucket if we haven't split that deep yet
		return min(shared_prefix(self.own, number), len(self.buckets) - 1)

	def contacts(self):#every contact in every bucket's nodes, not counting replacements, as one list
		return [contact for bucket in self.buckets for contact in bucket.nodes]#read this as two loops, the outer one first: for each bucket, for each contact in its nodes

	def find(self, number):#the contact with this ID if it's in a bucket's nodes, or None
		for contact in self.buckets[self.index_of(number)].nodes:
			if contact.id == number: return contact
		return None

	def replied(self, number, address, now):#a node answered a query of ours, which is the only way into the table: the answer carried the transaction ID we chose, so the node really is at that address. Returns None, or a contact the caller should ping, the least recently heard from questionable node of a full bucket, to find out whether the newcomer can have its place
		if number == self.own: return None#never ourselves
		for bucket in self.buckets:#a different ID at this same address is the same computer restarted with a new ID, so the old one is gone; rebuilding each list without it is Python's usual way to remove from a list
			bucket.nodes = [contact for contact in bucket.nodes if contact.address != address or contact.id == number]
			bucket.replacements = [contact for contact in bucket.replacements if contact.address != address or contact.id == number]
			self.promote(bucket)#if that opened a place, a waiting node takes it
		contact = self.find(number)
		if contact:#a node we already have: note the answer, and that's all
			contact.replied = now
			contact.failures = 0
			contact.address = address#a node we know may answer from a new address, and the answer is proof it's there
			contact.verified = verify_id(number, address[0])
			return None
		contact = Contact(number, address, now)
		if self.taken(address[0]): return None#this computer already has its one place in the table
		while True:#find it a place, splitting as many times as that takes
			bucket = self.buckets[self.index_of(number)]
			if self.crowded(bucket, contact): return None#and this bucket already has a node from the same network
			bucket.replacements = [waiting for waiting in bucket.replacements if waiting.id != number]#it may have been waiting here already
			if len(bucket.nodes) < bucket.limit:#room
				bucket.nodes.append(contact)
				return None
			for position, old in enumerate(bucket.nodes):#enumerate gives each item along with its position in the list
				if old.state(now) == 'bad':#a node that stopped answering gives up its place
					bucket.nodes[position] = contact
					return None
			if bucket is self.buckets[-1] and len(self.buckets) < bits and self.may_split(bucket, contact):#[-1] is the last item of a list; the last bucket is the one that can split, and 160 buckets is as deep as IDs go
				self.split()
				continue#back to the top of the loop, where the node's bucket may now be a different one, or the same one with room
			unverified = [old for old in bucket.nodes if not old.verified]
			if contact.verified and unverified:#the one case where a newcomer displaces a node that's still answering: its ID suits its address, and the bucket holds a node whose ID doesn't. The one heard from longest ago goes. This is how a bucket filled early with whoever answered comes to hold mostly verified nodes, which is what may_split asks before the table can grow deeper; libtorrent does the same in replace_node_impl
				bucket.nodes[bucket.nodes.index(min(unverified, key=lambda old: old.seen()))] = contact#.index finds a node's position in the list, and assigning to that position replaces it
				return None
			break#a full bucket of nodes that aren't bad, that can't split
		bucket.replacements.append(contact)#the newcomer waits
		if len(bucket.replacements) > k: bucket.replacements.pop(0)#and the one waiting longest without being heard from is forgotten
		questionable = [old for old in bucket.nodes if old.state(now) == 'questionable']
		if not questionable: return None#every node in the bucket is good, so they all stay
		return min(questionable, key=lambda old: old.seen())#the questionable node heard from longest ago; if it doesn't answer the caller's ping, failed below gives its place away

	def queried(self, number, address, now):#a node sent us a query. That alone doesn't get it into the table, since anyone can send a packet that claims any ID and, with UDP, any return address. Returns True when the node is new to us and we'd have a use for it, and then the caller pings it; only its answer, through replied above, adds it
		contact = self.find(number)
		if contact and contact.address == address: contact.queried = now#a query from a node that has answered us before counts toward keeping it good
		return self.wanted(number, address[0], now)

	def wanted(self, number, ip, now):#true for the ID and IP address of a node we don't have and would have a use for, so one worth a ping; the same question whether the node sent us a query or another node told us about it
		if number == self.own or self.find(number) or self.taken(ip): return False
		bucket = self.buckets[self.index_of(number)]
		if len(bucket.nodes) < bucket.limit or bucket is self.buckets[-1]: return True#there's room, or there could be after a split
		return any(old.state(now) != 'good' for old in bucket.nodes)#or the bucket has a node that might be on its way out

	def failed(self, number, now):#a node didn't answer a query of ours in time. Returns None, or the contact when the caller should ping it once more: BEP 5 gives a node a second chance before a newcomer takes its place
		bucket = self.buckets[self.index_of(number)]
		bucket.replacements = [waiting for waiting in bucket.replacements if waiting.id != number]#a node that goes silent while waiting just loses its turn
		contact = self.find(number)
		if not contact: return None
		contact.failures += 1
		if not bucket.replacements: return None#no one is waiting for the place, so the node stays, bad or not, until it answers again or someone new arrives; closest below never offers a bad node
		if contact.state(now) != 'bad': return contact
		bucket.nodes.remove(contact)#it's had its chances
		self.promote(bucket)#and the waiting node heard from most recently takes its place
		return None

	def taken(self, ip):#true when a node at this IP address is already in the table, in any bucket or waiting for one. A place in the table is for a computer, not for a claim: without this, one machine answering from a thousand ports under a thousand IDs could fill the table with itself. libtorrent has the same rule, on by default as dht_restrict_routing_ips. Addresses on this machine or the local network are let through, so that several nodes can run on one computer
		if is_local_ip(ip): return False
		return any(contact.address[0] == ip for bucket in self.buckets for contact in bucket.nodes + bucket.replacements)

	def crowded(self, bucket, contact):#true when this bucket already has a node from the newcomer's network, the second half of the same rule: someone with a block of neighboring addresses gets one place per bucket, not one per address
		if is_local_ip(contact.address[0]): return False
		network = network_of(contact.address[0])
		return any(network_of(old.address[0]) == network for old in bucket.nodes + bucket.replacements if old.id != contact.id)

	def may_split(self, bucket, contact):#whether this newcomer is allowed to make the last bucket split. Splitting is how the table grows toward our own ID, and on the live network some nodes answer every question with an ID invented to sit right beside whatever was asked about, ours included; let them in freely and they split the table a hundred buckets deep, around themselves. An invented ID can't also be one BEP 42 allows for the sender's IP address, so the rule, which is libtorrent's and on by default there as dht_prefer_verified_node_ids, is that only a verified newcomer may split a bucket, and only a bucket where at least two thirds of the nodes are verified too. An unverified node can still fill an open place; it just can't make the table deeper
		verified = len([old for old in bucket.nodes if old.verified])
		return contact.verified and verified > 0 and verified >= len(bucket.nodes)*2//3

	def split(self):#divide the last bucket in two: nodes that differ from our ID at this bucket's bit stay, and nodes that match us at least one bit further move to a new last bucket
		last = self.buckets[-1]
		depth = len(self.buckets) - 1#the last bucket's number, the count of leading bits its nodes must share with us to stay
		deeper = Bucket(depth + 1)
		def stays(contact): return shared_prefix(self.own, contact.id) == depth#a small function defined right here, for the four lines below: true for a node that shares exactly depth bits with us, and so differs at the next
		deeper.nodes = [contact for contact in last.nodes if not stays(contact)]
		deeper.replacements = [contact for contact in last.replacements if not stays(contact)]
		last.nodes = [contact for contact in last.nodes if stays(contact)]
		last.replacements = [contact for contact in last.replacements if stays(contact)]
		self.buckets.append(deeper)
		if len(deeper.nodes) > deeper.limit and len(self.buckets) < bits: self.split()#the far buckets shrink as they go, 128 then 64 then 32, so the nodes that moved can be more than the new bucket holds; it's the last bucket now, so split it in turn, by having this function call itself
		self.settle(last)
		self.settle(deeper)

	def settle(self, bucket):#after a split, make a bucket hold what it should: nodes beyond its limit go to wait, the ones that joined latest first, or if instead it has room, waiting nodes move in
		extra = bucket.nodes[bucket.limit:]#everything past the first limit items, which is nothing when the bucket isn't over
		bucket.nodes = bucket.nodes[:bucket.limit]
		bucket.replacements = (extra + bucket.replacements)[-k:]#[-k:] keeps the last k items of a list, here the k heard from most recently
		self.promote(bucket)

	def promote(self, bucket):#while a bucket has room and nodes waiting, move them in, the most recently heard from first; pop takes the last item of a list
		while len(bucket.nodes) < bucket.limit and bucket.replacements: bucket.nodes.append(bucket.replacements.pop())

	def closest(self, target, count, now):#the nodes we know closest to a target ID, nearest first, up to count of them: this is what we answer when another node asks, and where our own lookups start. Only nodes that answered the last query we sent them are offered. One unanswered query isn't enough to give a node's place away, but it is enough to stop vouching for it, since every node we name costs the asker a query and, if the node is gone, a wait; libtorrent draws the same line
		usable = [contact for contact in self.contacts() if contact.failures == 0]
		usable.sort(key=lambda contact: distance(contact.id, target))#sort a list in place, ranked by each contact's distance to the target
		return usable[:count]#the first count items, or all of them if there are fewer

	def next_refresh(self, now):#the node whose turn it is to be checked on: one we've never sent a query to, or else the one we've gone longest without sending one, looking in the buckets closest to us first; it's marked as asked now, so the next call picks another. None when the table is empty. Calling this every few seconds walks the whole table, over and over, which is how libtorrent keeps its table current: the same function, by the same name
		chosen = None
		for bucket in reversed(self.buckets):#the last bucket first, the nodes nearest our own ID
			for contact in bucket.nodes:
				if contact.asked is None:
					chosen = contact
					break#break leaves the inner loop
				if chosen is None or chosen.asked is not None and contact.asked < chosen.asked: chosen = contact
			if chosen is not None and chosen.asked is None: break#and this one the outer
		if chosen is not None: chosen.asked = now
		return chosen

	def full(self, number):#true when the bucket an ID belongs in has all the nodes it can hold
		bucket = self.buckets[self.index_of(number)]
		return len(bucket.nodes) >= bucket.limit

	def size(self):#how many nodes the table holds, not counting replacements
		return len(self.contacts())
