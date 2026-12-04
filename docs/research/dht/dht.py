import os
import sys
import json
import time
import select
import socket
import argparse

import bencode
import msg
from library import second, minute, from_base16, base16, is_ipv6, random_bytes
from node_id import random_id, say_id, id_from_bytes, id_to_bytes, shared_prefix, distance, bits
from node import Node

# The program you run. Everything that makes a DHT node a DHT node is in the other files, and none of them touches the network or the clock; this file is the part that does. It opens a UDP socket for IPv4 and one for IPv6, makes a Node for each, and then goes around a loop: wait a moment for a packet, hand any that arrive to the right node, give each node its tick, and send whatever packets the nodes hand back. It also prints what the nodes say is happening, and starts whatever you asked for on the command line.
#
# python3 dht.py                          join the DHT and stay, reporting on the routing table as it grows
# python3 dht.py distance ID ID           show the XOR distance between two IDs, each 40 characters or the word random
# python3 dht.py ping HOST:PORT           send one node one ping, and show both messages byte for byte
# python3 dht.py nodes ID                 find the nodes closest to an ID, showing each step of the lookup
# python3 dht.py peers INFOHASH           find peers sharing a torrent, named by its 40-character info hash
# python3 dht.py announce INFOHASH PORT   tell the DHT this computer is sharing a torrent on that port
#
# --messages     print every message as it goes out and comes in
# --port N       use this UDP port; left out, the system picks one
# --ipv4, --ipv6 run only that family's node
# --alone        start a private DHT of your own: a node that knows nobody and waits to be found
# --bootstrap HOST:PORT   join a private DHT through a node already in it, in place of the usual bootstrap hosts
#
# Between runs the program remembers its IDs and the nodes it knew, in a file named nodes.json beside it, and starts from them the next time, the way a BitTorrent client does. The bootstrap hosts are for a node's first run, or for when everything it remembers has gone. Delete the file to start from nothing. A private DHT neither reads nor writes the file.

routers = [#the bootstrap hosts: well-known names where a new node, which knows nobody, can ask for its first few nodes
	('dht.libtorrent.org', 25401),#run by libtorrent's author
	('dht.transmissionbt.com', 6881),#run by the Transmission project
	('router.bt.ouinet.work', 6881),#run by eQualitie
	('dht.ftorrent.com', 51420),#ours
]

saved_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nodes.json')#the file of remembered nodes, in the same folder as this file, wherever the program is run from
save_every = 5*minute#how often to save while running, so that a crash or a closed window loses little

started = time.monotonic()#a clock that only counts forward, in seconds, from some arbitrary start; unlike the time of day, it never jumps when the computer's clock is corrected, which is what measuring how long things take needs

def say(line):#print a line, with how many seconds the program has been running in front
	print(f'{time.monotonic() - started:7.1f}  {line}', flush=True)#an f-string fills each {} with a value; :7.1f means 7 characters wide with 1 digit after the point

def count(number, word):#a number and a word, with an s on the word unless the number is 1: 1 bit, 2 bits
	return f'{number} {word}' + ('' if number == 1 else 's')

def say_address(address):#an address as text, like 192.0.2.1:6881, with the brackets IPv6 needs to keep its colons apart from the port's
	if is_ipv6(address[0]): return f'[{address[0]}]:{address[1]}'
	return f'{address[0]}:{address[1]}'

def resolve(hosts, family):#look up the addresses of named hosts in one family, socket.AF_INET for IPv4 or socket.AF_INET6 for IPv6, skipping any that have none there
	found = []
	for host, port in hosts:
		try: answers = socket.getaddrinfo(host, port, family, socket.SOCK_DGRAM)#ask the system's resolver, which may return several addresses
		except OSError: continue#no such name, or no address in this family
		address = answers[0][4][:2]#the first answer's address, cut down to the pair of IP address and port; IPv6 answers carry two more values we don't use
		if address[0].startswith('::ffff:'): continue#asked for the IPv6 address of a host that has only IPv4, some systems answer with the IPv4 address dressed as IPv6, which the IPv6 node can't use
		if address not in found: found.append(address)
	return found

def open_socket(family, port):#a UDP socket in one family, bound to a port on every address this computer has; None if the computer doesn't have that family
	try:
		sock = socket.socket(family, socket.SOCK_DGRAM)
		if family == socket.AF_INET6: sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)#keep the IPv6 socket to IPv6, so the two sockets, and the two nodes, stay separate
		sock.bind(('', port))#'' means every address; port 0 lets the system choose a free port
		return sock
	except OSError: return None

def load():#what was saved last time: a dictionary from family name, 'IPv4' or 'IPv6', to that node's ID and the nodes it knew; empty when there's no file, or when the file isn't what we expect, in which case we simply start from nothing
	try:
		with open(saved_path) as file: saved = json.load(file)#with closes the file when the indented part ends, even on an error
		found = {}
		for name in ('IPv4', 'IPv6'):
			if name not in saved: continue
			nodes = [(id_from_bytes(from_base16(number)), (ip, port)) for number, ip, port in saved[name]['nodes'] if is_ipv6(ip) == (name == 'IPv6') and 0 < port < 65536]
			found[name] = (id_from_bytes(from_base16(saved[name]['id'])), nodes)
		return found
	except (OSError, ValueError, KeyError, TypeError): return {}#no file, not JSON, or JSON of some other shape

def save(running):#write each node's ID and the nodes in its table to the file, as JSON a person can read; written beside the old file and then renamed over it, so a crash partway leaves the last good copy
	saved = {}
	for sock, node, name in running:
		saved[name] = {'id': base16(id_to_bytes(node.id)), 'nodes': [[base16(id_to_bytes(number)), address[0], address[1]] for number, address in node.remember()]}
	try:
		with open(saved_path + '.tmp', 'w') as file: json.dump(saved, file, indent='\t')
		os.replace(saved_path + '.tmp', saved_path)
	except OSError as problem: say(f'could not save {saved_path}: {problem}')

class Watcher:#what the nodes tell us is happening, turned into lines on the screen; each node calls its watcher with an event's name and details

	def __init__(self, family, messages):
		self.family = family#'IPv4' or 'IPv6', to start each line with
		self.messages = messages#true to print every message, not just the larger events
		self.follow = []#lookups to narrate step by step, the ones a command started

	def __call__(self, name, **details):#Python runs __call__ when an object is called like a function; **details gathers the named values into a dictionary
		if name == 'lookup': say(f'{self.family} lookup started: {details["lookup"].why} {say_id(details["lookup"].target)}')
		elif name == 'found':
			lookup = details['lookup']
			asked = len([candidate for candidate in lookup.candidates if candidate.state != 'new'])
			silent = len([candidate for candidate in lookup.candidates if candidate.state == 'failed'])
			say(f'{self.family} lookup finished: {lookup.why}, asked {count(asked, "node")}, {silent} never answered, {len(lookup.closest())} closest answered' + (f', {count(len(lookup.peers), "peer")}' if lookup.method == 'get_peers' else ''))
		elif name == 'external': say(f'{self.family} other nodes see us at {details["ip"]}')
		elif name == 'id': say(f'{self.family} our ID is now {say_id(details["new"])}, made from that address')
		elif name == 'stored': say(f'{self.family} storing peer {say_address(details["peer"])} for {say_id(details["info_hash"])}')
		elif name == 'step' and details['lookup'] in self.follow:#an answer arrived in a lookup we're narrating
			lookup = details['lookup']
			line = f'{self.family} step {lookup.find(details["address"]).step}: {say_id(details["id"])[:8]} shares {count(shared_prefix(details["id"], lookup.target), "bit")} with the target, named {count(details["named"], "node")}'
			if details['peers']: line += f' and {count(details["peers"], "peer")}'
			say(line)
		elif not self.messages: return
		elif name == 'step': return
		elif name == 'ask': say(f'{self.family} > {details["method"]} to {say_address(details["address"])}')
		elif name == 'reply': say(f'{self.family} < reply to {details["method"]} from {say_address(details["address"])} {say_id(details["id"])}')
		elif name == 'query': say(f'{self.family} < {details["method"]} from {say_address(details["address"])} {say_id(details["id"])}')
		elif name == 'timeout': say(f'{self.family} no answer to {details["method"]} from {say_address(details["address"])}')
		elif name == 'refused': say(f'{self.family} < error {details["code"]} {details["text"]} to {details["method"]} from {say_address(details["address"])}')
		elif name == 'malformed': say(f'{self.family} < not a message from {say_address(details["address"])}: {details["problem"]}')

def say_table(family, node):#one line on a node's routing table: how many nodes, and how many in each bucket, farthest first
	counts = ' '.join(str(len(bucket.nodes)) for bucket in node.table.buckets)
	say(f'{family} table: {count(node.table.size(), "node")} in {count(len(node.table.buckets), "bucket")}: {counts}')

def say_buckets(family, node, now):#the whole routing table, a line for each bucket that has anything in it
	print(f'{family} routing table of {say_id(node.id)}')
	for bucket in node.table.buckets:
		if not bucket.nodes: continue
		states = [contact.state(now) for contact in bucket.nodes]
		verified = len([contact for contact in bucket.nodes if contact.verified])
		print(f'  bucket {bucket.number:3}: {len(bucket.nodes):3} of {bucket.limit:3} nodes, {states.count("good"):3} good, {states.count("questionable"):3} questionable, {states.count("bad"):2} bad, {verified:3} with IDs that suit their addresses, {len(bucket.replacements)} waiting')

def show(value, indent=''):#print a decoded message so a person can read it: a dictionary as a line for each key, and bytes as text when they are text and in base 16 when they aren't
	if isinstance(value, dict):
		for key in value:
			if isinstance(value[key], dict):
				print(f'{indent}{key.decode("ascii", "replace")}:')
				show(value[key], indent + '    ')
			else: print(f'{indent}{key.decode("ascii", "replace")}: {show_one(value[key])}')
	else: print(indent + show_one(value))

def show_one(value):#a single value from a message as text
	if isinstance(value, bytes):
		if value and all(32 < byte < 127 for byte in value): return value.decode('ascii')#every byte is a visible character
		return f'{len(value)} bytes, {base16(value)}'
	if isinstance(value, list): return '[' + ', '.join(show_one(item) for item in value) + ']'
	return str(value)

def show_wire(data):#the bytes of a packet on one line, exactly as sent, except that a byte that isn't a visible character is shown as a dot
	return ''.join(chr(byte) if 32 < byte < 127 else '.' for byte in data)#chr turns a number into the character with that code

def read_id(text, parser):#an ID from the command line: 40 characters of base 16, or the word random
	if text == 'random': return random_id()
	try: return id_from_bytes(from_base16(text))
	except ValueError: parser.error('an ID or info hash is 40 characters of 0-9 and a-f, like e75a1a6b922815d64cfa9b8904208d3a85143495, or the word random')

def read_address(text):#HOST:PORT from the command line to a pair; split at the last colon, so an IPv6 address in brackets keeps its own
	host, colon, port = text.rpartition(':')
	return host.strip('[]'), int(port)

def command_distance(a, b):#show two IDs, their XOR, and what it means
	def binary(number): return ' '.join(f'{byte:08b}' for byte in id_to_bytes(number)[:4]) + ' ...'#the first 4 of the 20 bytes, each as 8 binary digits
	both = shared_prefix(a, b)
	print(f'a        {say_id(a)}')
	print(f'b        {say_id(b)}')
	print(f'a xor b  {say_id(distance(a, b))}')
	print()
	print(f'a        {binary(a)}')
	print(f'b        {binary(b)}')
	print(f'a xor b  {binary(distance(a, b))}')
	print()
	if both == bits: print('They are the same ID, at distance zero.')
	elif both == 0: print(f'The very first bits differ, so the distance is a {bits}-bit number, as far apart as two IDs get,\nand each would keep the other in bucket 0 of its routing table.')
	else: print(f'The first {count(both, "bit")} match and the next differs, so the distance is a {bits - both}-bit number,\nand each would keep the other in bucket {both} of its routing table.')

def command_ping(where, v6, port):#send one ping to one node, and show the query and the reply as bytes and as what they mean
	family = socket.AF_INET6 if v6 else socket.AF_INET
	found = resolve([where], family)
	if not found: sys.exit(f'{where[0]} has no {"IPv6" if v6 else "IPv4"} address')
	sock = open_socket(family, port)
	if sock is None: sys.exit('this computer has no socket of that family')
	sock.settimeout(5*second)#give up waiting after 5 seconds
	own = random_id()
	query = msg.query(random_bytes(2), 'ping', own, {})
	began = time.monotonic()
	sock.sendto(query, found[0])
	print(f'sent {len(query)} bytes to {say_address(found[0])}')
	print(show_wire(query))
	show(bencode.decode(query), '    ')
	print()
	try: data, address = sock.recvfrom(65536)
	except OSError: sys.exit('no answer in 5 seconds')
	print(f'received {len(data)} bytes from {say_address(address[:2])} after {1000*(time.monotonic() - began):.0f} milliseconds')
	print(show_wire(data))
	try:
		show(bencode.decode(data), '    ')
		message = msg.read(data)
	except ValueError as problem: sys.exit(f'not a DHT message: {problem}')
	print()
	if message.kind == 'r':
		print(f'A reply from the node with ID {say_id(message.id)}.')
		if message.ip: print(f'It saw our ping arrive from {say_address(message.ip)}.')

def main():
	parser = argparse.ArgumentParser(description='A BitTorrent mainline DHT node, written to be read.')#argparse is Python's standard way to read a command line
	parser.add_argument('command', nargs='?', default='run', choices=['run', 'distance', 'ping', 'nodes', 'peers', 'announce'])#nargs='?' makes it optional
	parser.add_argument('arguments', nargs='*', help='what the command works on: IDs, an info hash, an address')#nargs='*' takes however many there are
	parser.add_argument('--port', type=int, default=0, help='the UDP port to use; left out, the system picks one')
	parser.add_argument('--bootstrap', action='append', metavar='HOST:PORT', help='join a private DHT through this node; may be given more than once')
	parser.add_argument('--alone', action='store_true', help='start a private DHT: a node with no bootstrap hosts')
	parser.add_argument('--ipv4', action='store_true', help='run only the IPv4 node')
	parser.add_argument('--ipv6', action='store_true', help='run only the IPv6 node')
	parser.add_argument('--messages', action='store_true', help='print every message sent and received')
	options = parser.parse_args()
	wanted = {'run': 0, 'distance': 2, 'ping': 1, 'nodes': 1, 'peers': 1, 'announce': 2}[options.command]#how many arguments each command takes
	if len(options.arguments) != wanted: parser.error(f'{options.command} takes {wanted} arguments; see the top of dht.py')

	if options.command == 'distance': return command_distance(read_id(options.arguments[0], parser), read_id(options.arguments[1], parser))
	if options.command == 'ping': return command_ping(read_address(options.arguments[0]), options.ipv6, options.port)

	target = None
	if options.command != 'run': target = read_id(options.arguments[0], parser)
	announce_port = int(options.arguments[1]) if options.command == 'announce' else None

	private = options.alone or bool(options.bootstrap)#a DHT of our own, apart from the real one
	hosts = routers
	if private: hosts = [read_address(text) for text in options.bootstrap or []]

	remembered = {} if private else load()
	now = time.monotonic()
	running = []#one entry for each family we run: the socket, the node, and the family's name
	for family, name in ((socket.AF_INET, 'IPv4'), (socket.AF_INET6, 'IPv6')):
		if name == 'IPv4' and options.ipv6 and not options.ipv4: continue#asked for the other family only
		if name == 'IPv6' and options.ipv4 and not options.ipv6: continue
		found = resolve(hosts, family)
		if private and not found and not (options.alone and name == ('IPv6' if options.ipv6 else 'IPv4')): continue#a private DHT runs in the one family its bootstrap node is in, and a node alone in IPv4 unless told --ipv6
		sock = open_socket(family, options.port)
		if sock is None: continue
		own, nodes = remembered.get(name, (random_id(), []))#the ID and nodes saved last time, or a new random ID and no nodes
		node = Node(own, family == socket.AF_INET6, found, now, Watcher(name, options.messages))
		node.remembered = nodes
		node.read_only = options.command != 'run'#a command that does one lookup and exits asks as a read-only node, so the nodes it asks don't add something to their tables that's about to vanish
		running.append((sock, node, name))
		say(f'{name} listening on UDP port {sock.getsockname()[1]}, ID {say_id(node.id)}, {len(nodes)} nodes remembered, {len(node.routers)} bootstrap hosts')
	if not running: sys.exit('no socket could be opened')
	if len(running) == 2:#each node knows the other, to answer a query that wants the other family's nodes
		running[0][1].sibling = running[1][1]
		running[1][1].sibling = running[0][1]

	lookups = None#the lookups the command asked for, one per node, once they've started
	reported = now
	saved = now
	try:
		while True:
			readable, writable, failed = select.select([sock for sock, node, name in running], [], [], second/10)#wait up to a tenth of a second for a packet to arrive on either socket
			now = time.monotonic()
			for sock, node, name in running:
				packets = []
				if sock in readable:
					try:
						data, address = sock.recvfrom(65536)#one whole UDP packet and who sent it
						packets += node.receive(data, address[:2], now)
					except OSError: pass#some systems report an earlier send's failure here; there's nothing to do about it
				packets += node.tick(now)
				for data, address in packets:
					try: sock.sendto(data, address)
					except OSError: pass#no route to that address, or the network is down: the packet is simply lost, as UDP packets may be, and the node's timeout will notice

			if target is not None and lookups is None and all(not node.routers or node.table.size() >= 8 or (node.bootstrapped is not None and not node.lookups) for sock, node, name in running):#the command waits until each node has somewhere to start from: 8 nodes in its table, or, in a network too small for that, the end of its lookup of its own ID, however many nodes that found; a node with no bootstrap hosts in its family has nothing to wait for
				if options.command == 'peers': lookups = [node.get_peers(target, now) for sock, node, name in running]
				elif options.command == 'announce': lookups = [node.announce(target, announce_port, False, now) for sock, node, name in running]
				else: lookups = [node.find_node(target, now) for sock, node, name in running]
				for (sock, node, name), lookup in zip(running, lookups): node.watch.follow.append(lookup)#have each node's watcher narrate its lookup; zip pairs the two lists up item by item

			if lookups is not None and all(lookup.done for lookup in lookups) and not any(node.rpc.waiting for sock, node, name in running if options.command == 'announce'):#finished, and for an announce, every node we announced to has answered or timed out
				for (sock, node, name), lookup in zip(running, lookups):
					print(f'{name}: the closest nodes found to {say_id(target)}')
					for candidate in lookup.closest(): print(f'  {say_id(candidate.id)} shares {shared_prefix(candidate.id, target):3} bits, at {say_address(candidate.address)}' + (', announced to' if options.command == 'announce' and candidate.token else ''))
					if options.command == 'peers':
						peers = sorted(lookup.peers)
						print(f'{name}: {count(len(peers), "peer")}')
						for peer in peers[:10]: print(f'  {say_address(peer)}')
						if len(peers) > 10: print(f'  and {len(peers) - 10} more')
				if not private: save(running)
				return

			if options.command == 'run' and now - reported >= 10*second:#every 10 seconds, a line on each table
				reported = now
				for sock, node, name in running: say_table(name, node)
			if now - saved >= save_every and not private:
				saved = now
				save(running)
	except KeyboardInterrupt:#ctrl+c
		print()
		for sock, node, name in running: say_buckets(name, node, time.monotonic())
		if not private: save(running)

if __name__ == '__main__':#true when this file is the one being run, rather than imported by another
	main()
