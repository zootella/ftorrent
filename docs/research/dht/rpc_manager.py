from library import random_bytes, second

# The questions we've asked and are still waiting on. Every query we send is written down here under its transaction ID, and a reply counts only if it matches one: the same transaction ID, from the same address we sent to. Anything else that claims to be a reply is dropped, so nobody can talk their way into our routing table or our lookups by sending answers to questions we never asked.
#
# This is also where a node failing to answer becomes a fact. UDP never says a packet was lost; the only sign is that time passes. A query unanswered after 15 seconds is given up on, and the node told, so the routing table can count the failure and a lookup can move on. libtorrent's version is src/kademlia/rpc_manager.cpp, with the same 15 seconds.

timeout = 15*second#how long we wait for an answer before deciding there won't be one

class Asked:#one query we sent: a plain holder for what we need to remember about it

	def __init__(self, transaction, address, method, number, lookup, now):
		self.transaction = transaction#the transaction ID we put in the query
		self.address = address#where we sent it, a pair of IP address and port
		self.method = method#which query it was, like 'find_node'
		self.id = number#the ID of the node we believe is at that address, or None when we don't know it, as with a bootstrap host
		self.lookup = lookup#the lookup this query is a step of, or None if it isn't part of one, as with a lone ping
		self.sent = now#when

class RpcManager:

	def __init__(self):
		self.waiting = {}#a dictionary from transaction ID to the Asked it belongs to

	def ask(self, address, method, number, lookup, now):#note a query we're about to send, and return its Asked, whose transaction ID goes in the message
		while True:#make up 2 random bytes, and again in the rare case they match a query still waiting
			transaction = random_bytes(2)
			if transaction not in self.waiting: break
		asked = Asked(transaction, address, method, number, lookup, now)
		self.waiting[transaction] = asked
		return asked

	def answered(self, transaction, address):#a reply or error arrived: return the Asked it answers and stop waiting for it, or None if it answers nothing we asked
		asked = self.waiting.get(transaction)
		if asked is None or asked.address != address: return None#the right transaction ID from the wrong address isn't an answer
		del self.waiting[transaction]#del removes a key from a dictionary
		return asked

	def expired(self, now):#stop waiting for every query sent more than the timeout ago, and return them, so the caller can tell whoever was counting on each
		late = [asked for asked in self.waiting.values() if now - asked.sent >= timeout]
		for asked in late: del self.waiting[asked.transaction]
		return late

	def asking(self, address):#true while a query to this address is still waiting, which the node checks so it doesn't ping the same stranger twice at once
		return any(asked.address == address for asked in self.waiting.values())
