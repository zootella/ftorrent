import os
import random
import socket
import hashlib
import ipaddress

# The bottom layer of the node: small helper functions the files above are written in. None of them knows anything about Kademlia, none keeps any state, and each does one thing a sentence can describe. They exist so the files that teach the protocol can say what they mean in a line, like random_bytes(20) or pack_address(ip, port), without stopping to show how Python does it. Everything here comes from Python's standard library; there is nothing to install.
#
# Three kinds of value pass through these helpers. Bytes are Python's bytes type, a fixed run of raw 8-bit values, written b'like this' in source. Numbers are Python's int, which has no size limit: a 160-bit number is as ordinary as a small one, and that is what lets a node ID be a plain number further up. Text is Python's str, used only for what a person reads or types, such as an IP address written out.

second = 1#time in this program is a number of seconds, and a duration is written as an amount of a unit, like 15*minute
minute = 60*second
hour = 60*minute

def random_bytes(count):#that many bytes from the operating system's secure random source, the right kind for IDs and secrets a stranger shouldn't be able to guess
	return os.urandom(count)

def random_number(below):#a random whole number from 0 up to but not including below; drawn from more bytes than the answer needs, so every answer is very nearly equally likely
	return bytes_to_number(random_bytes(below.bit_length()//8 + 9)) % below

def random_sample(items, count):#that many items picked at random from a list, or all of them, in random order, if it has fewer; an everyday choice nobody needs to be unable to predict, so Python's ordinary random module does it
	return random.sample(items, min(count, len(items)))

def sha1(data):#the 20-byte SHA-1 hash of some bytes; BitTorrent names torrents by this hash, which is why everything in the DHT is 160 bits wide
	return hashlib.sha1(data).digest()

def bytes_to_number(data):#read bytes as one whole number, first byte most significant, the order network protocols use, called big-endian
	return int.from_bytes(data, 'big')

def number_to_bytes(number, count):#write a number as exactly that many bytes, first byte most significant, with zeros in front if it's small; a number too big to fit is an error
	return number.to_bytes(count, 'big')

def base16(data):#bytes as text a person can read, two characters 0-9 a-f for each byte
	return data.hex()

def from_base16(text):#and back; text that isn't an even number of 0-9 a-f characters is an error
	return bytes.fromhex(text)

crc32c_table = []#256 numbers that let crc32c below take a whole byte at a time; built once, here, as the file loads, and never changed
for byte in range(256):
	value = byte
	for bit in range(8):#one step of the checksum's division for each of the byte's 8 bits
		if value & 1: value = (value >> 1) ^ 0x82f63b78#this constant is the Castagnoli polynomial, with its bits in reverse order
		else: value = value >> 1
	crc32c_table.append(value)

def crc32c(data):#the CRC32-C checksum of some bytes, as a 32-bit number; Python's standard library has the older CRC32 but not this one, which BEP 42 chose for node IDs because processors compute it in one instruction
	value = 0xffffffff
	for byte in data:#looping over bytes in Python gives each one as a number from 0 to 255
		value = crc32c_table[(value ^ byte) & 0xff] ^ (value >> 8)
	return value ^ 0xffffffff

def is_ipv6(ip):#true for an IPv6 address written as text, like 2001:db8::1, false for an IPv4 one, like 192.0.2.1; a colon is the difference
	return ':' in ip

def ip_to_bytes(ip):#an IP address from text to its raw form, 4 bytes for IPv4 and 16 for IPv6; text that isn't an address is an error
	if is_ipv6(ip): return socket.inet_pton(socket.AF_INET6, ip)
	return socket.inet_pton(socket.AF_INET, ip)

def bytes_to_ip(data):#and back, the family told by the length: 4 bytes are IPv4, 16 are IPv6, and anything else is an error
	if len(data) == 4: return socket.inet_ntop(socket.AF_INET, data)
	if len(data) == 16: return socket.inet_ntop(socket.AF_INET6, data)
	raise ValueError('an IP address is 4 or 16 bytes, not ' + str(len(data)))

def pack_address(ip, port):#an IP address and port in BitTorrent's compact form: the address's raw bytes, then the port as 2 bytes, so 6 bytes for IPv4 and 18 for IPv6
	return ip_to_bytes(ip) + number_to_bytes(port, 2)

def unpack_address(data):#and back, to a pair of the IP address as text and the port as a number; data[:-2] is all but the last 2 bytes, and data[-2:] is the last 2
	return bytes_to_ip(data[:-2]), bytes_to_number(data[-2:])

local_networks = [ipaddress.ip_network(block) for block in (#the blocks of addresses set aside for use inside one machine or one local network; the IPv4 ones are the list in BEP 42, and the IPv6 ones are their counterparts, as libtorrent has them
	'127.0.0.0/8',#this machine itself, loopback
	'10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16',#private networks, like the one a home router makes
	'169.254.0.0/16',#link-local, what a machine gives itself when nothing assigns it an address
	'::1/128',#loopback in IPv6
	'fe80::/10',#link-local in IPv6
	'fc00::/7',#private networks in IPv6, called unique local addresses
)]

def is_local_ip(ip):#true for an address that only means something on this machine or this local network, like 127.0.0.1 or 192.168.1.5, and so can't be an address on the internet
	address = ipaddress.ip_address(ip)
	return any(address in network for network in local_networks)#Python's own address.is_private isn't used because it also counts blocks reserved for other reasons; an IPv4 address is simply never in an IPv6 block, and the other way around

def network_of(ip):#the neighborhood an IP address belongs to, as text: for IPv4 the address with its last number dropped, a block of 256 called a /24, and for IPv6 its first half, a /64. One home or one small host usually has addresses in a single such block, so two nodes in the same one are likely one party
	return str(ipaddress.ip_network(ip + ('/64' if is_ipv6(ip) else '/24'), strict=False))#strict=False lets us name the block by any address inside it

def is_usable_ip(ip):#false for an address no node can be reached at: all zeros, which means no address, or a multicast address, which names a group of machines rather than one; a stranger's message can claim any address, and these are the ones never worth a packet
	address = ipaddress.ip_address(ip)
	return not (address.is_unspecified or address.is_multicast or ip == '255.255.255.255')#the last is IPv4's broadcast address, everyone on the local network at once

def split_every(data, size):#cut bytes into pieces of one size, in order, as a list; leftover bytes at the end that don't fill a piece are left out
	return [data[start:start + size] for start in range(0, len(data) - size + 1, size)]#range counts start up from 0 in steps of size, and data[a:b] is the bytes from position a up to but not including b
