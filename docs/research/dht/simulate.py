import sys
import time
import heapq

import routing_table

from library import second, minute, random_number
from node_id import random_id, sort_closest, shared_prefix
from node import Node

# A whole DHT in one program, with no internet. A node never touches the network or the clock; it is handed packets and the time, and hands packets back. So the same Node that dht.py connects to a real socket can be connected, by the hundred, to a list in memory and a clock that is just a number. Nothing is simplified: these nodes build routing tables, run lookups, time out, and expire tokens exactly as they do on the internet, only faster, since an hour here takes a second.
#
# test.py uses this to check that the node works. Run on its own, this file uses it to measure the thing Kademlia promises, that finding the closest nodes to an ID takes a number of steps that grows very slowly as the network grows:
#
# python3 simulate.py              networks of 100, 300, and 1000 nodes
# python3 simulate.py 50 500       or the sizes you name
#
# For each size it builds the network, has fifty nodes each look up a random ID, and compares what they found with the right answer, which it knows because, unlike any node, it can see every node there is.

class Network:#a whole DHT inside this one program: any number of nodes, a made-up clock, and packets that travel by being put on a list. The nodes are the real thing, the same Node that dht.py connects to a real socket; they can't tell, because a node never touches the network or the clock itself

	def __init__(self):
		self.now = 0.0#the time, in seconds, which only moves when run moves it; an hour here takes a moment
		self.nodes = {}#a dictionary from address to the Node there
		self.flying = []#packets on their way, each a tuple of arrival time, a counter, the bytes, where from, and where to; heapq keeps the soonest first, and the counter breaks ties between packets that arrive together
		self.count = 0
		self.delay = 50/1000#how long a packet takes to arrive, 50 milliseconds

	def address(self, number):#the address of the node with this number: 10.0.0.1 and up, addresses from a block set aside for local networks, so BEP 42 leaves these nodes' IDs alone
		return ('10.' + str(number >> 16 & 255) + '.' + str(number >> 8 & 255) + '.' + str(number & 255), 6881)

	def add(self, number, routers):#a new node at that numbered address, which bootstraps from the given addresses
		node = Node(random_id(), False, routers, self.now)
		self.nodes[self.address(number)] = node
		return node

	def send(self, packets, source):#put packets a node wants sent on their way
		for data, destination in packets:
			self.count += 1
			heapq.heappush(self.flying, (self.now + self.delay, self.count, data, source, destination))

	def run(self, duration):#let that much time pass, a tenth of a second at a step: deliver each packet that's due, and tick every node twice a second
		end = self.now + duration
		step = 0
		while self.now < end:
			self.now += second/10
			step += 1
			while self.flying and self.flying[0][0] <= self.now:#[0] is the soonest packet, and its [0] the time it arrives
				due, count, data, source, destination = heapq.heappop(self.flying)
				node = self.nodes.get(destination)
				if node: self.send(node.receive(data, source, self.now), destination)#a packet to an address with no node just vanishes, as on the real internet
			if step % 5 == 0:#every fifth step; % is the remainder after division
				for address, node in list(self.nodes.items()): self.send(node.tick(self.now), address)

	def grow(self, count):#a network of that many nodes: node 1 is the bootstrap host, and the rest join through it half a second apart, then everyone gets a minute for their tables to fill in
		router = self.address(1)
		self.add(1, [])
		for number in range(2, count + 1):
			self.add(number, [router])
			self.run(second/2)
		self.run(1*minute)

def measure(count, plain):#build a network of that many nodes, run fifty lookups, and print a line about them; plain is true to give every bucket 8 nodes, as BEP 5 describes, in place of the larger far buckets the node really uses
	began = time.monotonic()
	larger = routing_table.far_buckets
	if plain: routing_table.far_buckets = []#reach into the routing table's file and take its list of larger sizes away, for this one measurement
	network = Network()
	network.grow(count)
	network.run(10*minute)#ten more minutes of upkeep, so tables are as full as they'd be on a network that's been up a while
	router = network.nodes[network.address(1)]
	everyone = [node.id for node in network.nodes.values() if node is not router]
	lookups = []
	for repeat in range(50):
		node = network.nodes[network.address(2 + random_number(count - 1))]#any node but the bootstrap host
		target = random_id()
		lookups.append((node, target, node.find_node(target, network.now)))
	network.run(1*minute)
	steps, asked, right, known = 0, 0, 0, 0
	for node, target, lookup in lookups:
		found = lookup.closest()
		truth = [number for number in sort_closest(everyone, target) if number != node.id][:8]#the 8 nodes really closest to the target
		right += len(set(candidate.id for candidate in found) & set(truth))#how many of those the lookup found; & on two sets is what they have in common
		steps += max(candidate.step for candidate in found)#how many answers deep the lookup had to go
		asked += len([candidate for candidate in lookup.candidates if candidate.state != 'new'])#how many nodes it sent a query to
	for node in network.nodes.values(): known += node.table.size()
	routing_table.far_buckets = larger#and put it back
	print(f'{count:6} nodes, {"8 in every bucket" if plain else "larger far buckets"}:   each knows {known/count:5.0f}   a lookup takes {steps/50:4.1f} steps and asks {asked/50:5.1f} nodes   finds {100*right/400:5.1f}% of the true closest 8   ({time.monotonic() - began:.0f} seconds to simulate {network.now/minute:.0f} minutes)')#an f-string fills each {} with a value, and what follows a colon inside one is how wide and how many decimal places

if __name__ == '__main__':#true when this file is the one being run, rather than imported by another
	sizes = [int(text) for text in sys.argv[1:]] or [100, 300, 1000]#the numbers on the command line, or these three when there are none; an empty list counts as false, so or picks the second
	for count in sizes:
		measure(count, True)
		measure(count, False)
