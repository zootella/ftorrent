from library import second, minute, is_local_ip

# A limit on how much any one IP address can ask of us. A node answers strangers, and each answer costs a little work and a packet, so without a limit one sender, broken or hostile, could keep a node busy answering it alone, or use the node's answers as traffic aimed at whatever return address it forged. The limit is libtorrent's, from its file of the same name, src/kademlia/dos_blocker.cpp: an address that sends more than 5 packets a second, averaged over 10 seconds, is ignored entirely for the next 5 minutes. A node behaving normally comes nowhere near that; our own upkeep sends any one node a packet every few minutes.
#
# Addresses on this machine or the local network are never limited. Several nodes run on one computer all share the address 127.0.0.1, and together they would trip a limit meant for one sender.

window = 10*second#the stretch of time packets are counted over
most = 50#how many packets one address may send in a window: 5 a second
block = 5*minute#how long an address that goes over is ignored
tracked = 1000#how many addresses we keep counts for at once, so that the counts themselves can't be used to fill our memory

class DosBlocker:

	def __init__(self):
		self.seen = {}#a dictionary from IP address to a list of three numbers: when its current window started, how many packets it has sent in it, and the time until which it's blocked

	def allow(self, ip, now):#count a packet from this IP address, and return whether to read it, True, or drop it unread, False
		if is_local_ip(ip): return True
		if ip not in self.seen:
			if len(self.seen) >= tracked: self.forget(now)
			self.seen[ip] = [now, 0, 0]
		record = self.seen[ip]
		if now < record[2]: return False#blocked
		if now - record[0] >= window:#its window has run out: start a new one
			record[0] = now
			record[1] = 0
		record[1] += 1
		if record[1] <= most: return True
		record[2] = now + block#over the limit
		return False

	def forget(self, now):#make room: drop every address that isn't blocked and whose window has run out, and if that frees nothing, as in a flood from many addresses at once, drop the counts for all that aren't blocked
		for ip in list(self.seen):#list() copies the keys, since a dictionary can't change while a loop walks it
			if now >= self.seen[ip][2] and now - self.seen[ip][0] >= window: del self.seen[ip]
		if len(self.seen) >= tracked: self.seen = {ip: record for ip, record in self.seen.items() if now < record[2]}
		if len(self.seen) >= tracked: self.seen = {}
