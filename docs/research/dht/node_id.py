from library import random_bytes, random_number, bytes_to_number, number_to_bytes, base16, crc32c, ip_to_bytes, is_local_ip

# Node IDs, and the distance between them, which is the one idea all of Kademlia is built on.
#
# Every node picks a 160-bit ID. Every torrent already has a 160-bit name, its info hash. Kademlia puts both in the same space of numbers, from 0 to 2^160 - 1, and defines how far apart any two of them are: write both in binary, and compare them bit by bit with exclusive or, XOR, which gives 1 where the bits differ and 0 where they match. Read the result as a number, and that number is the distance. Two IDs that agree in their first bits and differ only near the end are close; two that differ in the very first bit are as far apart as it gets, at least half the whole space.
#
# This distance has nothing to do with where a computer is. Two nodes in the same room are usually far apart, and a node's closest neighbors are scattered around the world. It is only a way of deciding, for any ID or info hash, which nodes are responsible for it: the ones whose IDs are closest.
#
# In this program an ID is a Python int, a whole number, because Python's numbers have no size limit and 160 bits is no trouble. That makes the distance a single operator, a ^ b, and makes closer and farther the ordinary < and >. On the wire an ID is 20 bytes, and id_from_bytes and id_to_bytes convert at that edge. libtorrent's version of this file is src/kademlia/node_id.cpp.

bits = 160#the width of an ID, the size of a SHA-1 hash
size = bits//8#the same in bytes, 20; in Python / always gives a fraction and // divides to a whole number

def random_id():#a new ID chosen at random, every one of the 2^160 equally likely
	return bytes_to_number(random_bytes(size))

def id_from_bytes(data):#an ID as it arrives in a message, 20 bytes, to the number we work with; any other length is not an ID
	if len(data) != size: raise ValueError('an ID is 20 bytes, not ' + str(len(data)))
	return bytes_to_number(data)

def id_to_bytes(number):#an ID to the 20 bytes that go in a message
	return number_to_bytes(number, size)

def say_id(number):#an ID as text for a person, 40 characters of base 16, so IDs that share leading bits visibly start the same
	return base16(id_to_bytes(number))

def distance(a, b):#the XOR distance between two IDs, itself a 160-bit number; ^ is Python's XOR operator, the same symbol C uses
	return a ^ b

def closer(a, b, target):#true when ID a is closer to the target than ID b is
	return distance(a, target) < distance(b, target)

def sort_closest(ids, target):#the IDs in a new list, closest to the target first; key= tells sorted what to rank each ID by, and lambda writes that small function in place
	return sorted(ids, key=lambda number: distance(number, target))

def shared_prefix(a, b):#how many leading bits two IDs have in common, from 0, when their first bits differ, to 160, when they're the same ID; this is what the routing table sorts nodes into buckets by
	return bits - distance(a, b).bit_length()#bit_length is how many bits a number needs, which for a distance is everything from its first 1 on; the matching bits in front of that are the zeros we count

def random_id_near(other, prefix):#a random ID that shares exactly that many leading bits with another and differs at the next one, which is to say a random ID at a chosen distance; the routing table uses this to look for nodes in one particular bucket
	if prefix >= bits: return other#all 160 bits shared leaves only the ID itself
	tail = bits - prefix - 1#how many bits come after the first one that differs
	flip = 1 << tail#a number with a single 1, at the position of the bit that must differ; << shifts bits left, so 1 << n is 2 to the power n
	keep = (other >> (tail + 1)) << (tail + 1)#the other ID with everything after its shared prefix set to 0
	return keep | ((other ^ flip) & flip) | random_number(flip)#the shared prefix, then the other ID's next bit flipped, then random bits to the end; | is OR, which here just fits the three parts together, and & is AND, which here keeps one bit

# The rest of this file is BEP 42, the DHT security extension. If a node may pick any ID, then someone can pick eight IDs right next to a particular info hash and become the nodes responsible for it. BEP 42 ties the first 21 bits of an ID to the node's IP address, so the IDs a node can choose from are limited by the addresses it can use. A node can't see its own public address from behind a home router, so it learns it from the other nodes, who say in their replies what address they saw the message come from. Nothing forces a node to comply, but nodes that do prefer other nodes that do.

ipv4_mask = bytes([0x03, 0x0f, 0x3f, 0xff])#which bits of an IPv4 address count toward the ID: fewer from the first bytes, so that someone who holds a whole block of neighboring addresses gains little from it
ipv6_mask = bytes([0x01, 0x03, 0x07, 0x0f, 0x1f, 0x3f, 0x7f, 0xff])#and of an IPv6 address, where only the first 8 of its 16 bytes are used, since the last 8 are the part a single connection can change freely

def secure_prefix(ip, r):#the 32-bit number BEP 42 computes from an IP address and a small random number r from 0 to 7, whose top 21 bits a compliant ID must start with; r lets up to 8 nodes share one address, as they do behind a home router
	raw = ip_to_bytes(ip)
	mask = ipv6_mask if len(raw) == 16 else ipv4_mask
	masked = bytearray(a & b for a, b in zip(raw, mask))#zip pairs the address's bytes with the mask's and stops at the shorter, so an IPv6 address contributes its first 8 bytes; bytearray is bytes that can be changed in place
	masked[0] |= r << 5#r goes into the top 3 bits of the first byte, which the mask left clear
	return crc32c(bytes(masked))

def secure_id(ip, r=None, rest=None):#an ID that complies with BEP 42 for a node at that IP address; r and rest are normally left out and chosen at random, and can be given to reproduce a known answer
	if r is None: r = random_number(256)#the whole random byte goes at the end of the ID, where others read it, and its low 3 bits are the r above
	if rest is None: rest = random_bytes(size)
	crc = secure_prefix(ip, r & 0x7)
	first = number_to_bytes(crc, 4)
	third = (first[2] & 0xf8) | (rest[2] & 0x7)#21 bits is two whole bytes and the top 5 bits of a third, whose low 3 bits are free
	return id_from_bytes(first[:2] + bytes([third]) + rest[3:19] + bytes([r]))#bytes 4 through 19 are free too, and the last byte is r, so anyone can redo the calculation

def verify_id(number, ip):#true when an ID's first 21 bits are what BEP 42 says they must be for a node at that IP address; a local address always passes, since such a node isn't reachable from the internet under that address and the rule has nothing to say about it
	if is_local_ip(ip): return True
	raw = id_to_bytes(number)
	crc = secure_prefix(ip, raw[19] & 0x7)#the r this ID claims is in its last byte
	return (bytes_to_number(raw[:4]) ^ crc) >> (32 - 21) == 0#XOR the ID's first 32 bits with the expected ones and shift away all but the top 21; zero means all 21 matched
