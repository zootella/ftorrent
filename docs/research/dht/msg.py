import bencode
from library import pack_address, unpack_address, split_every, is_usable_ip, is_ipv6
from node_id import id_from_bytes, id_to_bytes

# The messages nodes send each other, which BEP 5 calls KRPC: each one is a single bencoded dictionary in a single UDP packet. There are three kinds, told apart by the key y.
#
# A query, y = q, asks a node to do something. It names a method under q and carries its arguments under a, and every query's arguments include the asker's own ID. There are four methods. ping: are you there? find_node: which nodes do you know closest to this ID? get_peers: who is sharing this torrent, and failing that, which nodes do you know closest to it? announce_peer: I am sharing this torrent, on this port.
#
# A reply, y = r, answers a query, with its values under r, always including the answerer's ID. An error, y = e, refuses one, with a number and a sentence under e.
#
# UDP has no connections, so nothing ties a reply to its query except the key t, the transaction ID: the asker makes up a couple of bytes, and the answerer copies them back. This matters for more than bookkeeping. A reply that carries the right t from the right address proves the node there received our query, which someone forging packets from elsewhere can't do without seeing our traffic.
#
# The functions in the first half of this file write messages, and return bytes ready to send. read, in the second half, takes bytes a stranger sent and returns a Message with every field checked: the right type, the right length, or it isn't there. Nothing above this file ever touches a value from the network that read hasn't checked. libtorrent's counterparts are src/kademlia/msg.cpp, which checks, and the building of messages in node.cpp and rpc_manager.cpp.

version = b'FF\x00\x01'#the optional key v says what software a node runs, two letters and two bytes of version number; libtorrent sends LT, Transmission TR

def query(transaction, method, own, arguments, read_only=False):#a query: method is text like 'ping', own is our ID, and arguments is a dictionary of whatever else the method takes, which may be empty; read_only, normally left out, marks the query as coming from a node that won't answer queries itself
	a = {b'id': id_to_bytes(own)}
	a.update(arguments)#copy the method's own arguments in beside our ID
	packet = {b't': transaction, b'y': b'q', b'q': method.encode('ascii'), b'a': a, b'v': version}
	if read_only: packet[b'ro'] = 1#BEP 43: please don't add me to your routing table
	return bencode.encode(packet)

def reply(transaction, own, values, address):#a reply: values is a dictionary of what the answer holds beyond our ID, and address is where the query came from, which we report back under ip so the asker learns its own public address, the part of BEP 42 every node does for every other
	r = {b'id': id_to_bytes(own)}
	r.update(values)
	return bencode.encode({b't': transaction, b'y': b'r', b'r': r, b'ip': pack_address(address[0], address[1]), b'v': version})#address is a pair, and [0] and [1] are its IP address and port

def error(transaction, code, text):#an error: BEP 5's codes are 201 generic, 202 server, 203 protocol, such as a malformed packet or a bad token, and 204 method unknown
	return bencode.encode({b't': transaction, b'y': b'e', b'e': [code, text.encode('ascii')], b'v': version})

def pack_nodes(contacts):#nodes in compact form for a reply: for each, its 20-byte ID and then its packed address, all run together; the receiver knows each is 26 bytes for IPv4 or 38 for IPv6
	return b''.join(id_to_bytes(contact.id) + pack_address(contact.address[0], contact.address[1]) for contact in contacts)

def pack_peers(addresses):#peers for a reply: a list of packed addresses, each its own byte string, 6 bytes for IPv4 or 18 for IPv6
	return [pack_address(ip, port) for ip, port in addresses]#for ip, port in takes each address pair apart as it goes

class Malformed(ValueError):#the error read raises for a packet that isn't a proper message; it is a kind of ValueError, Python's ordinary error for a bad value, with two things added

	def __init__(self, text, transaction=None, code=203):
		super().__init__(text)#let ValueError set itself up with the sentence that says what's wrong
		self.transaction = transaction#the sender's transaction ID, when the packet was a query and we got far enough to read one, so the node can send an error back; None otherwise, and then the packet is just dropped
		self.code = code#which error number to send

class Message:#a message that has been checked: a plain holder for the fields below, each None, Python's value for nothing, unless the message had it and it was valid
	kind = None#'q', 'r', or 'e'
	transaction = None#the bytes under t
	version = None#the bytes under v
	id = None#the sender's ID, as a number
	method = None#in a query, the method's name as text
	target = None#in a query, the ID being asked about, as a number: find_node's target or get_peers's and announce_peer's info_hash
	port = None#in announce_peer, the port the peer accepts BitTorrent connections on
	implied_port = False#in announce_peer, true when the sender asks us to use the port its packet came from instead, which is what a node behind a home router wants, since the router may have changed it
	token = None#in announce_peer, the token being presented; in a reply to get_peers, the token being given out
	read_only = False#in a query, true when the sender marked itself as a node that asks but can't answer, BEP 43's key ro
	want = None#in a query, which families of node the asker wants, a list that may hold 'n4', 'n6', or both
	nodes = None#in a reply, the IPv4 nodes it names, a list of pairs of ID and address
	nodes6 = None#and the IPv6 nodes
	peers = None#in a reply to get_peers, the peers it names, a list of addresses
	ip = None#in a reply, our own address as the answerer saw it
	code = None#in an error, the number
	text = None#in an error, the sentence

def read(data):#bytes from the network to a checked Message, or Malformed
	try: packet = bencode.decode(data)
	except ValueError: raise Malformed('not bencoded')
	if not isinstance(packet, dict): raise Malformed('not a dictionary')
	message = Message()
	message.transaction = take(packet, b't', bytes)
	if message.transaction is None or len(message.transaction) > 32: raise Malformed('no transaction ID')#ours are 2 bytes and no client's are long; we copy this back, so it gets a limit
	message.version = take(packet, b'v', bytes)
	kind = packet.get(b'y')#.get reads a key and gives None instead of an error when it's missing
	if kind == b'q': read_query(packet, message)
	elif kind == b'r': read_reply(packet, message)
	elif kind == b'e': read_error(packet, message)
	else: raise Malformed('not a query, reply, or error')
	return message

def read_query(packet, message):#fill in a Message from a query; from here on a problem is worth an error reply, so every Malformed carries the transaction ID
	message.kind = 'q'
	t = message.transaction
	method = take(packet, b'q', bytes)
	a = take(packet, b'a', dict)
	if method is None or a is None: raise Malformed('a query with no method or no arguments', t)
	message.method = method.decode('ascii', 'replace')#bytes to text; a byte that isn't a plain character becomes a placeholder rather than an error, and such a name matches no method we know
	message.id = take_id(a, b'id')
	if message.id is None: raise Malformed('a query with no ID', t)
	message.read_only = take(packet, b'ro', int) not in (None, 0)#beside a, not inside it; present and not zero means yes
	wanted = take(a, b'want', list)
	if wanted is not None: message.want = [item.decode('ascii', 'replace') for item in wanted if isinstance(item, bytes)]
	if message.method == 'find_node':
		message.target = take_id(a, b'target')
		if message.target is None: raise Malformed('find_node with no target', t)
	if message.method in ('get_peers', 'announce_peer'):
		message.target = take_id(a, b'info_hash')
		if message.target is None: raise Malformed(message.method + ' with no info_hash', t)
	if message.method == 'announce_peer':
		message.token = take(a, b'token', bytes)
		if message.token is None: raise Malformed('announce_peer with no token', t)
		message.implied_port = take(a, b'implied_port', int) not in (None, 0)#present and not zero means yes
		message.port = take(a, b'port', int)
		if not message.implied_port and (message.port is None or not 0 < message.port < 65536): raise Malformed('announce_peer with no usable port', t)

def read_reply(packet, message):#fill in a Message from a reply; a bad reply is dropped without an answer, since answering answers could go on forever
	message.kind = 'r'
	r = take(packet, b'r', dict)
	if r is None: raise Malformed('a reply with no values')
	message.id = take_id(r, b'id')
	if message.id is None: raise Malformed('a reply with no ID')
	message.token = take(r, b'token', bytes)
	message.nodes = unpack_nodes(take(r, b'nodes', bytes), 26)
	message.nodes6 = unpack_nodes(take(r, b'nodes6', bytes), 38)
	values = take(r, b'values', list)
	if values is not None:
		message.peers = []
		for value in values:
			if isinstance(value, bytes) and len(value) in (6, 18):#each peer is its own byte string, and one that's the wrong size is skipped
				ip, port = unpack_address(value)
				if port != 0 and is_usable_ip(ip): message.peers.append((ip, port))
	seen = take(packet, b'ip', bytes)#note this one sits beside r, not inside it
	if seen is not None and len(seen) in (6, 18): message.ip = unpack_address(seen)

def read_error(packet, message):#fill in a Message from an error
	message.kind = 'e'
	e = take(packet, b'e', list)
	if e is None or len(e) < 2 or not isinstance(e[0], int) or not isinstance(e[1], bytes): raise Malformed('an error without a number and a sentence')
	message.code = e[0]
	message.text = e[1][:200].decode('ascii', 'replace')#at most 200 bytes of it, since it's only ever shown to a person

def take(dictionary, key, kind):#the value under a key if it's there and is the kind of thing we expect, a Python type like bytes, int, list, or dict; otherwise None, so a missing value and a wrong one read the same
	value = dictionary.get(key)
	if isinstance(value, kind) and not isinstance(value, bool): return value
	return None

def take_id(dictionary, key):#the ID under a key, as a number, if it's there and is exactly 20 bytes; otherwise None
	value = take(dictionary, key, bytes)
	if value is None or len(value) != 20: return None
	return id_from_bytes(value)

def unpack_nodes(data, size):#compact nodes to a list of pairs of ID and address, each node size bytes long, 26 or 38; None when the reply had none, and nodes at addresses nobody could be at are skipped
	if data is None: return None
	found = []
	for piece in split_every(data, size):
		ip, port = unpack_address(piece[20:])#the first 20 bytes are the ID, and the rest the address
		if port != 0 and is_usable_ip(ip): found.append((id_from_bytes(piece[:20]), (ip, port)))
	return found
