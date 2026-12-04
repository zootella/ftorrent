
# Bencoding is the format every DHT message travels in, the same one a .torrent file is written in. It has four kinds of value, and each has one way to be written:
#
# a whole number is i, its digits, and e: 42 is i42e
# a string of bytes is its length, a colon, and the bytes: spam is 4:spam
# a list is l, its items one after another, and e: [spam, 42] is l4:spami42ee
# a dictionary is d, its keys and values alternating, and e, with keys that are byte strings in sorted order: {cow: moo} is d3:cow3:mooe
#
# In Python those four are int, bytes, list, and dict, so encode turns a Python value into bytes for the wire, and decode turns bytes from the wire back into a Python value. Sorted keys mean a value has exactly one encoding, which matters for torrents, whose name is a hash of bencoded bytes; DHT messages just inherit the rule.
#
# decode reads bytes a stranger sent, so it trusts nothing: every length is checked against the bytes actually there, nesting can only go so deep, and anything that isn't well-formed bencoding raises ValueError, Python's ordinary error for a bad value, which the caller catches to drop the packet.

deepest = 10#how many lists and dictionaries may sit inside one another; a DHT message uses 3, and a limit keeps a hostile packet of thousands of nested lists from exhausting Python's call stack, since decode calls itself once per level; libtorrent's limit for DHT packets is also 10

def encode(value):#a Python value to its bencoded bytes
	if isinstance(value, bool): raise TypeError('bencoding has no true or false')#checked first because in Python True and False also count as the ints 1 and 0
	if isinstance(value, int): return b'i' + str(value).encode('ascii') + b'e'#str() writes the number in decimal digits as text, and .encode turns that text into bytes
	if isinstance(value, bytes): return str(len(value)).encode('ascii') + b':' + value
	if isinstance(value, list): return b'l' + b''.join(encode(item) for item in value) + b'e'#b''.join glues the encoded items together with nothing between them
	if isinstance(value, dict):
		if not all(isinstance(key, bytes) for key in value): raise TypeError('a bencoded dictionary key must be bytes')
		return b'd' + b''.join(encode(key) + encode(value[key]) for key in sorted(value)) + b'e'#sorted puts the keys in byte order, as the format requires
	raise TypeError('bencoding has no way to write a ' + type(value).__name__)

def decode(data):#bencoded bytes to the Python value they hold; the bytes must be exactly one value, with nothing after it
	value, end = decode_at(data, 0, 0)
	if end != len(data): raise ValueError('extra bytes after the bencoded value')
	return value

def decode_at(data, at, depth):#read the one value that starts at position at, and return it along with the position just past it, which is where the next value starts; depth counts how many lists and dictionaries we're inside
	kind = data[at:at + 1]#the single byte that says which of the four kinds this is; a slice like this is empty, rather than an error, when at is past the end
	if kind == b'i':
		end = data.find(b'e', at)#the position of the e that closes the number, or -1 if there isn't one
		if end == -1: raise ValueError('a number with no end')
		return number_from(data[at + 1:end]), end + 1
	if kind == b'l':
		if depth >= deepest: raise ValueError('nested too deep')
		items = []
		at += 1
		while data[at:at + 1] != b'e':#items come one after another until the closing e
			if at >= len(data): raise ValueError('a list with no end')
			item, at = decode_at(data, at, depth + 1)
			items.append(item)
		return items, at + 1
	if kind == b'd':
		if depth >= deepest: raise ValueError('nested too deep')
		pairs = {}
		at += 1
		while data[at:at + 1] != b'e':#a key, then its value, until the closing e
			if at >= len(data): raise ValueError('a dictionary with no end')
			key, at = decode_at(data, at, depth + 1)
			if not isinstance(key, bytes): raise ValueError('a dictionary key that is not a byte string')
			value, at = decode_at(data, at, depth + 1)
			pairs[key] = value#keys out of order or repeated are let through, the last one winning, as libtorrent does; being strict about a stranger's sorting would gain nothing
		return pairs, at + 1
	if kind.isdigit():#a byte string, which starts with the digits of its length
		colon = data.find(b':', at)
		if colon == -1: raise ValueError('a byte string with no colon')
		length = number_from(data[at:colon])
		end = colon + 1 + length
		if end > len(data): raise ValueError('a byte string longer than the data that holds it')#the check that matters most: never believe a length a stranger wrote
		return data[colon + 1:end], end
	raise ValueError('not bencoding')

def number_from(digits):#the number a run of decimal digit bytes spells, with a minus sign allowed in front; only real digits pass, because Python's own int() would also accept spaces, underscores, and a plus sign
	body = digits[1:] if digits[:1] == b'-' else digits#the digits without the minus sign, if there is one
	if not body.isdigit() or len(body) > 20: raise ValueError('not a number')#20 digits is more than any 64-bit number needs, and a limit keeps a packet from making us convert a number thousands of digits long
	return int(digits)
