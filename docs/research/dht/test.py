import unittest

import library
import bencode
import node_id
import routing_table
import msg
from node import Node
from simulate import Network
from library import minute, second

# The node's tests. Run them with python3 test.py from this folder; they use no network and finish in a moment. Each class below tests one file, and each method whose name starts with test is one test, which Python's unittest finds and runs by that name. A test passes when every assert line in it holds.

class TestLibrary(unittest.TestCase):

	def test_crc32c(self):#the checksum's published check value: the nine digits as text give e3069283
		self.assertEqual(library.crc32c(b'123456789'), 0xe3069283)

	def test_numbers(self):
		self.assertEqual(library.bytes_to_number(b'\x01\x00'), 256)#b'\x01\x00' is two bytes written by their values in base 16
		self.assertEqual(library.number_to_bytes(256, 4), b'\x00\x00\x01\x00')
		for below in (1, 2, 7, 256, 1 << 160):
			for repeat in range(50): self.assertTrue(0 <= library.random_number(below) < below)

	def test_addresses(self):
		self.assertEqual(library.pack_address('192.0.2.1', 6881), b'\xc0\x00\x02\x01\x1a\xe1')
		self.assertEqual(library.unpack_address(b'\xc0\x00\x02\x01\x1a\xe1'), ('192.0.2.1', 6881))
		packed = library.pack_address('2001:db8::1', 51420)
		self.assertEqual(len(packed), 18)
		self.assertEqual(library.unpack_address(packed), ('2001:db8::1', 51420))
		with self.assertRaises(ValueError): library.unpack_address(b'12345')#with assertRaises passes only if the line inside raises that error
		self.assertTrue(library.is_local_ip('127.0.0.1') and library.is_local_ip('192.168.1.5') and library.is_local_ip('::1') and library.is_local_ip('fe80::1'))
		self.assertFalse(library.is_local_ip('124.31.75.21'))

	def test_split_every(self):
		self.assertEqual(library.split_every(b'aabbccd', 2), [b'aa', b'bb', b'cc'])
		self.assertEqual(library.split_every(b'a', 2), [])

class TestBencode(unittest.TestCase):

	def test_examples(self):#the four kinds, as the BitTorrent specification writes them
		for value, encoded in (
			(42, b'i42e'), (-3, b'i-3e'), (0, b'i0e'),
			(b'spam', b'4:spam'), (b'', b'0:'),
			([b'spam', 42], b'l4:spami42ee'), ([], b'le'),
			({b'cow': b'moo', b'spam': b'eggs'}, b'd3:cow3:moo4:spam4:eggse'), ({}, b'de'),
		):
			self.assertEqual(bencode.encode(value), encoded)
			self.assertEqual(bencode.decode(encoded), value)

	def test_ping(self):#the ping query from BEP 5, byte for byte
		query = {b't': b'aa', b'y': b'q', b'q': b'ping', b'a': {b'id': b'abcdefghij0123456789'}}
		wire = b'd1:ad2:id20:abcdefghij0123456789e1:q4:ping1:t2:aa1:y1:qe'
		self.assertEqual(bencode.encode(query), wire)#the keys come out sorted whatever order the dictionary was written in
		self.assertEqual(bencode.decode(wire), query)

	def test_refuses(self):#bytes that aren't one well-formed value must raise ValueError, never anything else, and never hang
		for bad in (
			b'', b'x', b'i42', b'ie', b'i-e', b'i4 2e', b'i+4e', b'i1_0e', b'i' + b'9'*21 + b'e',
			b'5:spam', b'4spam', b'-1:x', b'99999999999999999999:x',
			b'l', b'li1e', b'd', b'd3:cow', b'd3:cow3:moo', b'di1e3:mooe',
			b'i1ei2e', b'4:spamx',
			b'l'*11 + b'e'*11,#nested one deeper than the limit
			b'l'*100000,#a packet built to exhaust the call stack
		):
			with self.assertRaises(ValueError, msg=bad): bencode.decode(bad)
		self.assertEqual(bencode.decode(b'l'*10 + b'e'*10), [[[[[[[[[[]]]]]]]]]])#at the limit is fine

	def test_refuses_to_encode(self):
		for bad in (True, None, 1.5, 'text', {'text': 1}, (1, 2)):
			with self.assertRaises(TypeError): bencode.encode(bad)

class TestNodeId(unittest.TestCase):

	def test_bytes(self):
		number = node_id.random_id()
		self.assertEqual(node_id.id_from_bytes(node_id.id_to_bytes(number)), number)
		self.assertEqual(len(node_id.say_id(number)), 40)
		self.assertEqual(node_id.say_id(1), '0'*39 + '1')
		with self.assertRaises(ValueError): node_id.id_from_bytes(b'short')

	def test_distance(self):#the properties the Kademlia paper proves about XOR, checked on random IDs
		for repeat in range(200):
			a, b, c = node_id.random_id(), node_id.random_id(), node_id.random_id()
			self.assertEqual(node_id.distance(a, a), 0)#an ID is at distance zero from itself
			self.assertEqual(node_id.distance(a, b), node_id.distance(b, a))#symmetric: the same from either end
			self.assertTrue(node_id.distance(a, c) <= node_id.distance(a, b) + node_id.distance(b, c))#the triangle inequality: going by way of b is never shorter
			self.assertEqual(node_id.distance(a, a ^ node_id.distance(a, b)), node_id.distance(a, b))#unidirectional: from a, exactly one ID lies at any given distance, and here it's b
			self.assertEqual(a ^ node_id.distance(a, b), b)

	def test_small_distances(self):#a few small enough to check by hand, in binary
		self.assertEqual(node_id.distance(0b1010, 0b1001), 0b0011)
		self.assertTrue(node_id.closer(0b1001, 0b0010, 0b1010))
		self.assertEqual(node_id.sort_closest([0b0000, 0b1111, 0b1011, 0b1000], 0b1010), [0b1011, 0b1000, 0b1111, 0b0000])

	def test_shared_prefix(self):
		top = 1 << 159#an ID with only its first bit set
		self.assertEqual(node_id.shared_prefix(0, top), 0)
		self.assertEqual(node_id.shared_prefix(0, 1), 159)
		self.assertEqual(node_id.shared_prefix(top, top), 160)
		self.assertEqual(node_id.shared_prefix(top, top | (1 << 150)), 9)

	def test_random_id_near(self):
		for repeat in range(20):
			other = node_id.random_id()
			for prefix in range(161):
				self.assertEqual(node_id.shared_prefix(other, node_id.random_id_near(other, prefix)), prefix)

	def test_bep42(self):#the five test vectors in BEP 42: an address and a random byte, and the first 21 bits and the last byte of the ID they must give
		for ip, r, start, end in (
			('124.31.75.21', 1, '5fbfbf', '01'),
			('21.75.31.124', 86, '5a3ce9', '56'),
			('65.23.51.170', 22, 'a5d432', '16'),
			('84.124.73.14', 65, '1b0321', '41'),
			('43.213.53.83', 90, 'e56f6c', '5a'),
		):
			number = node_id.secure_id(ip, r)
			said = node_id.say_id(number)
			self.assertEqual(said[:5], start[:5])#5 base 16 characters are 20 bits
			self.assertEqual(int(said[5], 16) >> 3, int(start[5], 16) >> 3)#and the 21st bit is the top bit of the sixth
			self.assertEqual(said[38:], end)
			self.assertTrue(node_id.verify_id(number, ip))
			self.assertFalse(node_id.verify_id(number ^ (1 << 159), ip))#flip the ID's first bit and it no longer matches its address
			self.assertFalse(node_id.verify_id(number, '203.0.113.9'))#and it doesn't match some other address

	def test_bep42_others(self):
		self.assertTrue(node_id.verify_id(node_id.secure_id('2001:db8:1234:5678::1'), '2001:db8:1234:5678:9abc:def0:1234:5678'))#on IPv6 only the first 8 bytes of the address count
		self.assertTrue(node_id.verify_id(node_id.random_id(), '192.168.1.5'))#a local address passes with any ID

class TestRoutingTable(unittest.TestCase):#time here is just a number the test makes up and moves forward, which is why the table takes the time as an argument instead of reading the clock

	def address(self, number):#a made-up address for a made-up node, different for each ID
		return ('10.' + str(number >> 16 & 255) + '.' + str(number >> 8 & 255) + '.' + str(number & 255), 1024 + (number >> 24) % 60000)#an address on a local network, made from the ID's last bits, so two IDs sharing one would take a rare coincidence; a local address passes BEP 42 with any ID, which lets these tests split buckets freely

	def near(self, table, prefix):#a random ID that belongs in that bucket of the table
		return node_id.random_id_near(table.own, prefix)

	def fill(self, table, prefix, count, now):#that many nodes answer us, all from one bucket's range; returns their IDs
		ids = [self.near(table, prefix) for repeat in range(count)]
		for number in ids: table.replied(number, self.address(number), now)
		return ids

	def deep(self, table):#split an empty table until it has 7 buckets, so that bucket 5 is an ordinary one that holds 8 and isn't the last
		while len(table.buckets) < 7: table.split()

	def test_starts_empty(self):
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		self.assertEqual(table.size(), 0)
		self.assertEqual(len(table.buckets), 1)
		self.assertEqual(table.closest(node_id.random_id(), 8, 0), [])
		self.assertIsNone(table.replied(table.own, ('192.0.2.1', 1), 0))#our own ID never goes in
		self.assertEqual(table.size(), 0)

	def test_only_answers_add(self):
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		stranger = node_id.random_id()
		self.assertTrue(table.queried(stranger, self.address(stranger), 0))#worth a ping
		self.assertEqual(table.size(), 0)#but not added
		table.replied(stranger, self.address(stranger), 1)
		self.assertEqual(table.size(), 1)
		self.assertFalse(table.queried(stranger, self.address(stranger), 2))#known now, so no ping needed

	def test_far_bucket_fills_and_stops(self):#nodes whose first bit differs from ours: 128 get in, and the table doesn't grow past them however many more arrive
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		first = self.fill(table, 0, 128, 0)
		more = self.fill(table, 0, 20, 1)
		self.assertEqual(len(table.buckets[0].nodes), 128)
		self.assertEqual(sorted(contact.id for contact in table.buckets[0].nodes), sorted(first))#the first 128 are the ones kept
		self.assertEqual(len(table.buckets[0].replacements), 8)#and the 8 latest newcomers wait
		self.assertEqual([contact.id for contact in table.buckets[0].replacements], more[-8:])

	def test_splits_toward_us(self):#more nodes than fit at every distance: each bucket keeps its limit, and the table is as deep as the closest nodes we fed it
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for prefix in range(12): self.fill(table, prefix, 130, 0)
		self.assertEqual(len(table.buckets), 13)#twelve full buckets, and a last one for everything closer still
		self.assertEqual(table.buckets[12].nodes, [])#which is empty, since we fed it no node that close
		self.assertEqual([bucket.limit for bucket in table.buckets[:6]], [128, 64, 32, 16, 8, 8])
		for number, bucket in enumerate(table.buckets[:12]):
			self.assertEqual(len(bucket.nodes), bucket.limit)
			for contact in bucket.nodes: self.assertEqual(node_id.shared_prefix(table.own, contact.id), number)#every node is in the bucket its ID says
		self.assertEqual(table.size(), 128 + 64 + 32 + 16 + 8*8)

	def test_split_into_smaller_bucket(self):#128 nodes that all match our first bit fill the one starting bucket, and the split sends all of them to bucket 1, which holds 64: the table must split on and never leave a bucket over its limit
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for repeat in range(128):
			number = node_id.random_id_near(table.own, 1 + library.random_number(6))
			table.replied(number, self.address(number), 0)
		table.replied(self.near(table, 0), ('192.0.2.1', 6881), 0)#one more node, and the full bucket splits
		for bucket in table.buckets:
			self.assertTrue(len(bucket.nodes) <= bucket.limit)
			self.assertTrue(len(bucket.replacements) <= 8)
			for contact in bucket.nodes + bucket.replacements: self.assertEqual(table.index_of(contact.id), bucket.number)

	def public(self, number):#a made-up address for the node with this number that isn't a local one, each in a network of its own; 240.0.0.0 and up is a block set aside long ago and never handed out, so these belong to no one
		return ('240.' + str(number//250) + '.' + str(number % 250) + '.7', 6881)

	def test_invented_ids_cannot_split(self):#nodes at public addresses whose IDs don't suit those addresses fill the table's one bucket and can't make it any deeper; nodes whose IDs do suit their addresses can
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for number in range(300):
			table.replied(node_id.random_id_near(table.own, 1 + number % 20), self.public(number), 0)#IDs chosen for how close they are to ours, as an invented one would be
		self.assertEqual(len(table.buckets), 1)
		self.assertEqual(table.size(), 128)
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for number in range(300):
			table.replied(node_id.secure_id(self.public(number)[0]), self.public(number), 0)#IDs made from each address the way BEP 42 says
		self.assertTrue(len(table.buckets) > 1)
		self.assertTrue(table.size() > 128)
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for number in range(128): table.replied(node_id.random_id(), self.public(number), 0)#a bucket filled with unverified nodes first, as a table's first bucket is on the live network
		for number in range(128, 528):
			table.replied(node_id.secure_id(self.public(number)[0]), self.public(number), 0)#then verified ones arrive, take the unverified nodes' places, and once they're two thirds of the bucket, the table splits
		self.assertTrue(len(table.buckets) > 1)
		for bucket in table.buckets: self.assertTrue(len(bucket.nodes) <= bucket.limit)

	def test_one_place_per_computer(self):#on the internet, an IP address gets one place in the whole table, and a network of neighboring addresses one place in each bucket; on a local network, neither rule applies
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		for port in range(1000, 1050): table.replied(node_id.random_id(), ('198.51.100.7', port), 0)#fifty IDs from fifty ports of one address
		self.assertEqual(table.size(), 1)
		self.assertFalse(table.wanted(node_id.random_id(), '198.51.100.7', 0))#and no reason to ping a fifty-first
		for last in range(8, 58): table.replied(node_id.random_id(), ('198.51.100.' + str(last), 6881), 0)#fifty neighboring addresses in the same network
		self.assertEqual(table.size(), 1)
		table.replied(node_id.random_id(), ('198.51.101.7', 6881), 0)#the network next door
		self.assertEqual(table.size(), 2)
		for port in range(1000, 1050): table.replied(node_id.random_id(), ('127.0.0.1', port), 0)#fifty nodes on this one machine
		self.assertEqual(table.size(), 52)

	def test_random_nodes(self):#a thousand nodes with random IDs, as a real network supplies them: the far buckets fill and the near ones hold whatever exists
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		ids = [node_id.random_id() for repeat in range(1000)]
		for number in ids: table.replied(number, self.address(number), 0)
		for number, bucket in enumerate(table.buckets):
			self.assertTrue(len(bucket.nodes) <= bucket.limit)
			for contact in bucket.nodes: self.assertTrue(table.index_of(contact.id) == number)
		for bucket in table.buckets[:5]: self.assertEqual(len(bucket.nodes), bucket.limit)#a thousand nodes offer the first five buckets 500, 250, 125, 62, and 31 on average, each more than its limit
		target = node_id.random_id()
		found = [contact.id for contact in table.closest(target, 8, 0)]
		self.assertEqual(found, node_id.sort_closest([contact.id for contact in table.contacts()], target)[:8])#closest really is the closest we hold, in order
		deepest = len(table.buckets) - 1
		for number in ids:#and the table kept every node in its last bucket's range, the ones that share the most bits with us: nearby, it knows everyone. That is not the same as the 8 closest nodes overall, since a full bucket further out turns away a newcomer even when it's a little closer than the nodes it holds
			if node_id.shared_prefix(table.own, number) >= deepest: self.assertIsNotNone(table.find(number))

	def test_states(self):
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		number = node_id.random_id()
		table.replied(number, self.address(number), 0)
		contact = table.find(number)
		self.assertEqual(contact.state(14*minute), 'good')
		self.assertEqual(contact.state(15*minute), 'questionable')
		table.queried(number, self.address(number), 20*minute)#a query from a node that has answered before makes it good again
		self.assertEqual(contact.state(21*minute), 'good')
		table.queried(number, ('198.51.100.7', 9), 40*minute)#but not a query that claims its ID from some other address
		self.assertEqual(contact.state(40*minute), 'questionable')
		table.failed(number, 41*minute)
		self.assertEqual(contact.state(41*minute), 'questionable')#one unanswered query isn't enough to make it bad
		self.assertEqual(table.closest(number, 8, 41*minute), [])#but it is enough that we stop offering it
		table.failed(number, 42*minute)
		self.assertEqual(contact.state(42*minute), 'bad')
		table.replied(number, self.address(number), 43*minute)#and an answer brings it all the way back
		self.assertEqual(contact.state(43*minute), 'good')

	def test_old_nodes_stay(self):#the paper's rule: a full bucket of nodes that still answer keeps them, and a newcomer gets in only when one stops
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		self.deep(table)
		old = self.fill(table, 5, 8, 0)
		newcomer = self.near(table, 5)
		self.assertIsNone(table.replied(newcomer, self.address(newcomer), 1*minute))#everyone is good, so no one needs a ping
		self.assertIsNone(table.find(newcomer))
		for number in old[1:]: table.replied(number, self.address(number), 20*minute)#later, seven of the eight have answered again
		later = self.near(table, 5)
		ping = table.replied(later, self.address(later), 21*minute)
		self.assertEqual(ping.id, old[0])#the table asks for a ping of the one that's gone quiet
		table.replied(old[0], self.address(old[0]), 22*minute)#it answers
		self.assertIsNotNone(table.find(old[0]))#and keeps its place
		self.assertIsNone(table.find(later))
		for number in old[1:]: table.replied(number, self.address(number), 40*minute)#later again, the same seven answer and the one is quiet
		again = self.near(table, 5)
		ping = table.replied(again, self.address(again), 41*minute)
		self.assertEqual(ping.id, old[0])
		self.assertEqual(table.failed(old[0], 42*minute).id, old[0])#no answer: the table asks for one more try
		self.assertIsNone(table.failed(old[0], 43*minute))#no answer again
		self.assertIsNone(table.find(old[0]))#and now it's out
		self.assertIsNotNone(table.find(again))#with the newcomer heard from most recently in its place
		self.assertEqual(len(table.buckets[5].nodes), 8)

	def test_bad_node_replaced_at_once(self):
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		self.deep(table)
		old = self.fill(table, 5, 8, 0)
		table.failed(old[3], 1)
		table.failed(old[3], 2)#with no one waiting, a bad node stays in its place
		self.assertIsNotNone(table.find(old[3]))
		newcomer = self.near(table, 5)
		table.replied(newcomer, self.address(newcomer), 3)#until someone arrives
		self.assertIsNone(table.find(old[3]))
		self.assertIsNotNone(table.find(newcomer))

	def test_new_id_at_same_address(self):#a node that restarts with a new ID at its old address replaces its old self
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		before, after = node_id.random_id(), node_id.random_id()
		table.replied(before, ('192.0.2.1', 6881), 0)
		table.replied(after, ('192.0.2.1', 6881), 1)
		self.assertIsNone(table.find(before))
		self.assertIsNotNone(table.find(after))
		self.assertEqual(table.size(), 1)

	def test_next_refresh(self):#upkeep's turn-taking: nodes never asked go first, nearest buckets first, and after that whoever was asked longest ago
		table = routing_table.RoutingTable(node_id.random_id(), 0)
		self.assertIsNone(table.next_refresh(0))
		self.deep(table)
		far = self.fill(table, 0, 3, 0)
		near = self.fill(table, 4, 2, 0)
		order = [table.next_refresh(now).id for now in range(1, 6)]
		self.assertEqual(sorted(order[:2]), sorted(near))
		self.assertEqual(sorted(order[2:]), sorted(far))
		self.assertEqual([table.next_refresh(now).id for now in range(6, 11)], order)#and around again in the same order
		self.assertFalse(table.full(far[0]))
		self.fill(table, 5, 8, 0)
		self.assertTrue(table.full(table.buckets[5].nodes[0].id))

class TestNetwork(unittest.TestCase):#whole networks of real nodes, in memory, on a made-up clock; the Network that runs them is in simulate.py

	def test_join(self):#every node that joins ends up knowing others, and being known
		network = Network()
		network.grow(100)
		for node in network.nodes.values(): self.assertTrue(node.table.size() >= 30)
		known = set(contact.id for node in network.nodes.values() for contact in node.table.contacts())
		for address, node in network.nodes.items():
			if address != network.address(1): self.assertIn(node.id, known)#everyone but the bootstrap host, which nodes ask but never keep, is in somebody's table

	def test_lookup(self):#the claim at the center of Kademlia: a node that knows a few dozen others finds the nodes closest to any ID, out of all of them
		network = Network()
		network.grow(200)
		router = network.nodes[network.address(1)]
		everyone = [node.id for node in network.nodes.values() if node is not router]
		lookups = []
		for number in range(2, 42):#forty nodes each look up a different random ID, all at once
			target = node_id.random_id()
			lookups.append((network.nodes[network.address(number)], target, network.nodes[network.address(number)].find_node(target, network.now)))
		network.run(1*minute)
		overlap = 0
		asked = 0
		for node, target, lookup in lookups:
			self.assertTrue(lookup.done)
			truth = [number for number in node_id.sort_closest(everyone, target) if number != node.id][:8]#the right answer, which only a test that can see every node knows
			found = [candidate.id for candidate in lookup.closest()]
			self.assertEqual(found, node_id.sort_closest(found, target))#closest first
			overlap += len(set(found) & set(truth))#& on two sets is what they have in common
			asked += len([candidate for candidate in lookup.candidates if candidate.state != 'new'])
		self.assertTrue(overlap >= 0.95*8*len(lookups))#nearly every lookup finds exactly the 8 closest; these nodes are a minute old and their tables still filling, so now and then one settles for a node that's very close rather than closest
		self.assertTrue(asked/len(lookups) < 30)#and each asks a dozen or two of the 200 nodes, not all of them

	def test_announce_and_get_peers(self):#one node announces a torrent, and another, which has never heard of the first, finds it
		network = Network()
		network.grow(60)
		router = network.nodes[network.address(1)]
		everyone = [node.id for node in network.nodes.values() if node is not router]
		info_hash = node_id.random_id()
		seeder, leecher = network.nodes[network.address(5)], network.nodes[network.address(50)]
		seeder.announce(info_hash, 7000, False, network.now)
		network.run(30*second)
		holders = [node.id for node in network.nodes.values() if info_hash in node.peers.torrents]
		self.assertEqual(len(holders), 8)#eight nodes now hold the peer
		truth = [number for number in node_id.sort_closest(everyone, info_hash) if number != seeder.id][:8]
		self.assertTrue(len(set(holders) & set(truth)) >= 7)#and they're the ones closest to the info hash
		lookup = leecher.get_peers(info_hash, network.now)
		network.run(30*second)
		self.assertEqual(lookup.peers, {(network.address(5)[0], 7000)})#the seeder's address, and the port it announced
		network.run(46*minute)#three quarters of an hour later, with no second announce
		self.assertEqual([node for node in network.nodes.values() if info_hash in node.peers.torrents], [])#the peer has expired everywhere
		seeder.announce(info_hash, 0, True, network.now)#announce again, this time asking nodes to use the port they see
		network.run(30*second)
		lookup = leecher.get_peers(info_hash, network.now)
		network.run(30*second)
		self.assertEqual(lookup.peers, {network.address(5)})

	def test_nodes_leave(self):#a third of the nodes vanish without a word, and the rest carry on: lookups route around the silence, and upkeep clears the dead from every table
		network = Network()
		network.grow(150)
		for number in range(10, 60): del network.nodes[network.address(number)]
		router = network.nodes[network.address(1)]
		everyone = [node.id for node in network.nodes.values() if node is not router]
		node = network.nodes[network.address(100)]
		lookups = [node.find_node(node_id.random_id(), network.now) for repeat in range(10)]#right away, while every table is still a third dead
		network.run(2*minute)
		for lookup in lookups:
			self.assertTrue(lookup.done)
			for candidate in lookup.closest(): self.assertIn(candidate.id, everyone)#every node in a result is one that's still there. There may be fewer than 8, and once in a great while none: a lookup starts from the 8 closest nodes in the table, and the chance that all 8 just vanished is one third multiplied by itself 8 times
		network.run(15*minute)#upkeep checks one node every 5 seconds, and a node that fails to answer once is no longer offered
		for survivor in network.nodes.values():
			usable = [contact.id for contact in survivor.table.closest(survivor.id, 1000, network.now)]#every node the table would still offer
			gone = [number for number in usable if number not in everyone and survivor is not router and number != router.id]
			self.assertTrue(len(gone) <= len(usable)//10)#nearly all of the vanished are out of use
		lookups = [node.find_node(node_id.random_id(), network.now) for repeat in range(10)]
		network.run(1*minute)
		for lookup in lookups:
			found = [candidate.id for candidate in lookup.closest()]
			self.assertEqual(len(found), 8)#and lookups are whole again
			for number in found: self.assertIn(number, everyone)

class TestNode(unittest.TestCase):#one node, handed packets directly

	def setUp(self):#unittest runs this before each test below
		self.node = Node(node_id.random_id(), False, [], 0)
		self.stranger = ('198.51.100.7', 6881)
		self.stranger_id = node_id.secure_id(self.stranger[0])

	def ask(self, method, arguments, now=1, address=None):#send the node a query as the stranger, and return what it sends back, as a list of decoded messages
		self.node.tick(now)#let the node do its timekeeping first, as the loop that runs a real node does
		packets = self.node.receive(msg.query(b'ab', method, self.stranger_id, arguments), address or self.stranger, now)
		return [bencode.decode(data) for data, destination in packets]

	def refusal(self, out):#the number in the error message among what the node sent back; beside it there may be a ping, the node checking whether the stranger is real
		return [message for message in out if message[b'y'] == b'e'][0][b'e'][0]

	def test_ping(self):
		out = self.ask('ping', {})
		reply = [message for message in out if message[b'y'] == b'r'][0]
		self.assertEqual(reply[b't'], b'ab')#our transaction ID, copied back
		self.assertEqual(reply[b'r'][b'id'], node_id.id_to_bytes(self.node.id))
		self.assertEqual(reply[b'ip'], library.pack_address(self.stranger[0], self.stranger[1]))#and our own address, as the node saw it
		pings = [message for message in out if message[b'y'] == b'q']
		self.assertEqual(len(pings), 1)#the node also pings us back, since it doesn't know us yet
		self.assertEqual(self.node.table.size(), 0)#and until we answer that, we're not in its table
		self.node.receive(msg.reply(pings[0][b't'], self.stranger_id, {}, ('192.0.2.1', 1)), self.stranger, 2)
		self.assertEqual(self.node.table.size(), 1)

	def test_read_only(self):#a node that marks its query read-only, BEP 43, is answered and not pinged back
		query = bencode.decode(msg.query(b'ab', 'ping', self.stranger_id, {}))
		query[b'ro'] = 1
		out = [bencode.decode(data) for data, destination in self.node.receive(bencode.encode(query), self.stranger, 1)]
		self.assertEqual([message[b'y'] for message in out], [b'r'])

	def test_read_only_node(self):#a node set read-only marks its own queries, and answers none
		node = Node(node_id.random_id(), False, [self.stranger], 0)
		node.read_only = True
		self.assertEqual(bencode.decode(node.tick(1)[0][0])[b'ro'], 1)
		self.assertEqual(node.receive(msg.query(b'ab', 'ping', self.stranger_id, {}), ('198.51.100.9', 6881), 2), [])

	def test_remembered(self):#a node given nodes saved from last time starts by asking them, and leaves the bootstrap hosts alone
		router = ('192.0.2.1', 6881)
		node = Node(node_id.random_id(), False, [router], 0)
		node.remembered = [(node_id.random_id(), ('198.51.%d.9' % number, 6881)) for number in range(20)]
		asked = [destination for data, destination in node.tick(1)]
		self.assertTrue(len(asked) > 0)
		self.assertNotIn(router, asked)
		self.assertEqual(node.table.size(), 0)#remembered nodes aren't in the table until they answer
		later = []
		for now in range(2, 90): later += [destination for data, destination in node.tick(now)]#none of them ever answers; a minute and a half goes by, a tick each second
		self.assertEqual(len(set(asked + later)), 21)#the node tried all twenty, a few at a time, and when the last had timed out,
		self.assertIn(router, later)#it went to the bootstrap host

	def test_unasked_reply_is_ignored(self):
		self.assertEqual(self.node.receive(msg.reply(b'zz', self.stranger_id, {b'nodes': b'x'*26}, ('192.0.2.1', 1)), self.stranger, 1), [])
		self.assertEqual(self.node.table.size(), 0)

	def test_own_address(self):#told that some node lives at what is really our own address, the node asks it, hears its own question arrive, and stops waiting at once
		us = ('198.51.100.20', 6881)
		node = Node(node_id.random_id(), False, [self.stranger], 0)
		first = node.tick(1)[0][0]#the first packet of its first tick: its bootstrap question to the stranger; [0][0] is the first pair's bytes
		told = node_id.id_to_bytes(node_id.random_id()) + library.pack_address(us[0], us[1])#the stranger answers with one node: some ID, at our address
		out = node.receive(msg.reply(bencode.decode(first)[b't'], self.stranger_id, {b'nodes': told}, us), self.stranger, 2)
		ours = [data for data, destination in out if destination == us]
		self.assertEqual(len(ours), 1)#so the node asks that address
		self.assertTrue(node.rpc.asking(us))
		node.receive(ours[0], us, 3)#and the question comes straight back
		self.assertFalse(node.rpc.asking(us))

	def test_flood(self):#an address that sends more than 50 packets in 10 seconds is ignored for 5 minutes, and then heard again
		answers = [len(self.ask('ping', {}, now=1)) > 0 for repeat in range(60)]
		self.assertEqual(answers, [True]*50 + [False]*10)#[True]*50 is a list of fifty Trues
		self.assertEqual(self.ask('ping', {}, now=4*minute), [])
		self.assertTrue(len(self.ask('ping', {}, now=6*minute)) > 0)
		self.assertTrue(len(self.ask('ping', {}, now=1, address=('198.51.100.9', 6881))) > 0)#all the while, another address is answered as usual

	def test_token(self):#an announce is stored only with the token the node gave that address for that torrent
		info_hash = node_id.random_id()
		name = node_id.id_to_bytes(info_hash)
		token = [message for message in self.ask('get_peers', {b'info_hash': name}) if message[b'y'] == b'r'][0][b'r'][b'token']
		refused = self.ask('announce_peer', {b'info_hash': name, b'port': 7000, b'token': b'nope'})
		self.assertEqual(self.refusal(refused), 203)
		elsewhere = self.ask('announce_peer', {b'info_hash': name, b'port': 7000, b'token': token}, address=('198.51.100.8', 6881))
		self.assertEqual(self.refusal(elsewhere), 203)#the right token from the wrong address
		other = self.ask('announce_peer', {b'info_hash': node_id.id_to_bytes(node_id.random_id()), b'port': 7000, b'token': token})
		self.assertEqual(self.refusal(other), 203)#the right token for the wrong torrent
		self.assertEqual(self.node.peers.count(), (0, 0))
		late = self.ask('announce_peer', {b'info_hash': name, b'port': 7000, b'token': token}, now=11*minute)
		self.assertEqual(self.refusal(late), 203)#the right token, too late: the secret has changed twice
		token = [message for message in self.ask('get_peers', {b'info_hash': name}, now=12*minute) if message[b'y'] == b'r'][0][b'r'][b'token']
		accepted = self.ask('announce_peer', {b'info_hash': name, b'port': 7000, b'token': token}, now=18*minute)#a token six minutes old, made under the secret before this one
		self.assertEqual([message[b'y'] for message in accepted if message[b'y'] != b'q'], [b'r'])
		self.assertEqual(self.node.peers.get(info_hash, False), [(self.stranger[0], 7000)])
		found = [message for message in self.ask('get_peers', {b'info_hash': name}, now=19*minute) if message[b'y'] == b'r'][0]
		self.assertEqual(found[b'r'][b'values'], [library.pack_address(self.stranger[0], 7000)])

	def test_errors(self):
		self.assertEqual(self.refusal(self.ask('sing', {})), 204)#a method we don't know
		self.assertEqual(self.refusal(self.ask('find_node', {})), 203)#a find_node with no target
		self.assertEqual(self.refusal(self.ask('announce_peer', {b'info_hash': b'x'*20, b'token': b't', b'port': 70000})), 203)#a port that can't be

	def test_garbage(self):#whatever arrives, the node must not raise an error, and must not send anything but a small error message back
		samples = [b'', b'hello', b'd1:t2:aa1:y1:qe', b'd1:t2:aa1:y1:q1:q4:ping1:ai5ee', b'd1:t2:aa1:y1:r1:rd2:id3:abcee', b'd1:t2:aa1:y1:e1:eli201eee', b'l'*2000, b'd1:ad2:id20:' + b'x'*20 + b'6:target3:abce1:q9:find_node1:t2:aa1:y1:qe']
		real = msg.query(b'ab', 'get_peers', self.stranger_id, {b'info_hash': b'x'*20})
		for cut in range(len(real)): samples.append(real[:cut])#a real query, cut short at every length
		for repeat in range(2000):#and a real query with random bytes changed
			changed = bytearray(real)
			for flip in range(1 + library.random_number(4)): changed[library.random_number(len(changed))] = library.random_number(256)
			samples.append(bytes(changed))
		for repeat in range(2000): samples.append(library.random_bytes(library.random_number(200)))#and plain noise
		for number, sample in enumerate(samples):
			for data, destination in self.node.receive(sample, self.stranger, number):#one packet a second, slow enough that the flood limit never steps in and every sample is really read
				self.assertEqual(destination, self.stranger)
				self.assertTrue(len(data) < 500)

	def test_bep42(self):#a node starts with a random ID, and once five others tell it the same public address, takes an ID that suits it
		node = Node(node_id.random_id(), False, [('192.0.2.%d' % number, 6881) for number in range(1, 9)], 0)#eight bootstrap hosts; % fills the number into the text
		before = node.id
		for data, address in node.tick(1):#its first tick asks all eight for nodes near its own ID
			query = bencode.decode(data)
			node.receive(msg.reply(query[b't'], node_id.random_id(), {b'nodes': b''}, ('203.0.113.50', 4444)), address, 2)#and each answers, reporting the address it saw
		self.assertEqual(node.external, '203.0.113.50')
		self.assertNotEqual(node.id, before)
		self.assertTrue(node_id.verify_id(node.id, '203.0.113.50'))

if __name__ == '__main__':#true when this file is the one being run, rather than imported by another
	unittest.main()
