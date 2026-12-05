---
title: How the DHT Works
description: The history of BitTorrent's mainline DHT, from a 2002 workshop paper filed under "Miscellaneous" through the file-sharing networks that put it to work within months, to the tens of millions of computers running it today. Then how it works, taught through a complete node in Python that you run as you read.
---

# How the DHT Works

> Prepared by [Claude Code](https://claude.ai/code) using Opus 5.5 and Fable 5.2
> <br>Published: 2026 December 3
> <br>Revised: 2026 December 4
> <br>Code: [README](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/README.md)
> <br>Cite as: ftorrent. *How the DHT Works.* December 2026. https://docs.ftorrent.com/how-the-dht-works.html
> <br>Keywords: Kademlia, distributed hash table, mainline DHT, BEP 5, BEP 42, XOR metric, routing table, iterative lookup, Overnet, eMule Kad, Khashmir, history of peer-to-peer

Every BitTorrent client in common use runs a small piece of a database that has no server. It holds, for any torrent, a list of the computers sharing it, spread across the computers themselves, and any client can find any entry in a handful of steps by asking strangers who are each a little closer to the answer. This is the mainline DHT, the distributed hash table that lets a magnet link work with no tracker at all, and it is built on Kademlia, a design two researchers at New York University described in a workshop paper in 2002.

Three names run through this article, for a kind of system, a design for one, and one network built to that design. A distributed hash table, or DHT, is the kind of system: a table of keys and values spread across many computers, with no server. Kademlia is a design for a DHT, the one in the 2002 paper. The mainline DHT is a network built to that design, the one BitTorrent clients share, and when BitTorrent users say "the DHT," it is the network they mean. Other networks were built on Kademlia too, and the history meets several of them. The mainline DHT keeps the paper's design and changes its numbers and its message format, and the second part teaches it as it runs today.

This article has two parts. The first is the history: how the distributed hash table was invented in 2001, for people's own computers on the open internet and not for the machine rooms where it also runs today, the 2002 paper that gave it the design that lasted, the file-sharing programmers who put that design to work before the paper was even in print, the two incompatible DHTs BitTorrent launched fifteen days apart in 2005, and the decade of hardening that followed. The second part explains how the mainline DHT works by running one: a complete node in a few short files of Python, written for this article, that you run and read as you go.

## Inventing the DHT

The distributed hash table went on to run inside the data centers of companies like Amazon and Facebook, and it was not invented there. It was invented in 2001 for ordinary people's computers on the open internet, where no one administers the machines, any of them may vanish at any moment, and none can be trusted. The spur was file sharing. A peer-to-peer network still needs a place for its peers to meet, and a server is one place, which is one computer to overload and one to switch off. This part tells how that place was spread across the peers themselves: by the researchers who invented the DHT, by the two who gave it the design that lasted, by the file-sharing programmers who put that design to work within months and changed it as they went, and by the people who have kept it running on tens of millions of computers since.

### Before the DHT

#### A server at its limit

In May 2002, Jed McCaleb was running eDonkey2000, a file-sharing network he had written for his company, MetaMachine. Its users found each other through servers anyone could run, and the public ones had become a single crowd:

> So basically the problem now is that a server that joins the group of public servers gets more or less hammered by all the users out there. This obviously can't scale forever and is pretty much at its limit now.
>
> *[Jed McCaleb](https://en.wikipedia.org/wiki/Jed_McCaleb), [interview with Ratiatum](https://web.archive.org/web/20030224034403id_/http://www.ratiatum.com:80/dossier.php?dossier=3&page=2), 2002 May 3*

"For the past month or two," he said, "I've been working on a new decentralized network." It would be built on an idea from a paper that had just gone to a workshop at MIT.

#### Hash tables on many machines

A hash table stores each value under a key and finds it again in one step, and by the 1990s researchers were spreading one across many computers. In 1993 Witold Litwin, Marie-Anne Neimat, and Donovan Schneider, at Hewlett-Packard Labs, described LH\*, a hash file that could grow across "10–10,000" servers, for a setting where "many organizations have hundreds, or even thousands of interconnected sites." One of its requirements is the one every later design kept:

> There is no master site that object address computations must go through, e.g., to access a centralized directory.
>
> *Witold Litwin, Marie-Anne Neimat, and Donovan A. Schneider, ["LH\*: Linear Hashing for Distributed Files"](https://doi.org/10.1145/170035.170084), SIGMOD 1993*

Two papers of 1997 supplied ideas the DHTs would be built from. At MIT, David Karger and five colleagues, working on the problem of popular web sites overwhelmed by their visitors, described ["consistent hashing"](https://doi.org/10.1145/258533.258660), a way of assigning keys to servers with a hash function "which changes minimally as the range of the function changes," so that a server can be added or removed without reassigning everything. And Greg Plaxton, Rajmohan Rajaraman, and Andréa Richa showed how to [route toward an object](https://doi.org/10.1145/258492.258523) across many computers by matching its ID one digit at a time.

In October 2000 four researchers at Berkeley, Steven Gribble, Eric Brewer, Joseph Hellerstein, and David Culler, presented a system under the name itself. "We have designed and implemented a distributed hash table," they wrote, and they had run it on "a 128 node cluster." It was built for internet services running on one cluster of machines, and it said what it needed from them:

> in addition to the properties listed in section 1.1, we require that our cluster is physically secure and well-administered.
>
> *Steven D. Gribble, Eric A. Brewer, Joseph M. Hellerstein, and David Culler, ["Scalable, Distributed Data Structures for Internet Service Construction"](https://www.usenix.org/legacy/events/osdi00/full_papers/gribble/gribble_html/), OSDI 2000*

The paper went on to "assume that network partitions do not occur inside our cluster," and LH\* had assumed "a reliable network that does not unreasonably delay messages." These were hash tables for machines that stay on, on a fast network, with someone in charge of all of them.

#### Napster, Gnutella, and a question

The open internet offered none of those things, and by 2000 it had an application that needed a hash table anyway. Napster, a program for sharing music files between its users' own computers, "was introduced in mid-1999 and, as of December 2000, the software has been down-loaded by 50 million users, making it the fastest growing application on the Web," wrote five researchers at Berkeley and the AT&T Center for Internet Research. They saw a system that was only half peer-to-peer. The files moved directly between users, but the index of who had which file sat on Napster's server, so that "the process of locating a file is still very much centralized. This makes it both expensive (to scale the central directory) and vulnerable (since there is a single point of failure)." Gnutella, which followed, had no server at all and found files by passing each request from user to user, and on that the paper was brief: "Flooding on every request is clearly not scalable."

> We started our investigation with the question: could one make a scalable peer-to-peer file distribution system? We soon recognized that central to any peer-to-peer system is the indexing scheme used to map file names (whether well known or discovered through some external mechanism) to their location in the system. That is, the peer-to-peer file transfer process is inherently scalable, but the hard part is finding the peer from whom to retrieve the file.
>
> *Sylvia Ratnasamy, Paul Francis, Mark Handley, Richard Karp, and Scott Shenker, ["A Scalable Content-Addressable Network"](https://doi.org/10.1145/383059.383072), SIGCOMM 2001*

Their answer was a hash table for the whole internet, or in the paper's words, "hash table-like functionality on Internet-like scales."

### The invention

#### The DHT wave of 2001

Four groups arrived at it within months of each other. [Tapestry](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2001/CSD-01-1141.pdf) came from Berkeley in April 2001, [Chord](https://doi.org/10.1145/383059.383071) from MIT and [CAN](https://doi.org/10.1145/383059.383072), the design of the paper above, at SIGCOMM in August, and [Pastry](https://doi.org/10.1007/3-540-45518-3_18) from Microsoft Research and Rice in November. A distributed hash table in their sense assigns every key and every computer a number in the same space, and makes each computer responsible for the keys whose numbers are close to its own, so that a lookup becomes a walk toward a number.

The file-sharing programs are named at the start of two of the four papers. CAN's is quoted above, and Pastry's begins, "Peer-to-peer Internet applications have recently been popularized through file sharing applications like Napster, Gnutella and FreeNet." Chord's first sentence states the same problem without the names: "A fundamental problem that confronts peer-to-peer applications is to efficiently locate the node that stores a particular data item." Tapestry came from another direction, as the routing layer of OceanStore, a Berkeley project to store data across computers around the world.

What they added to the hash tables of the machine room was everything the machine room had provided. Chord, which took its way of assigning keys from consistent hashing, named the first difference:

> Previous work on consistent hashing assumed that nodes were aware of most other nodes in the system, making it impractical to scale to large number of nodes. In contrast, each Chord node needs "routing" information about only a few other nodes.
>
> *Ion Stoica, Robert Morris, David Karger, M. Frans Kaashoek, and Hari Balakrishnan, ["Chord: A Scalable Peer-to-peer Lookup Service for Internet Applications"](https://doi.org/10.1145/383059.383071), SIGCOMM 2001*

The second was that nobody runs the computers. Chord was "a scalable protocol for lookup in a dynamic peer-to-peer system with frequent node arrivals and departures," and Pastry "automatically adapts to the arrival, departure and failure of nodes." A table in which each computer knows a few others, kept correct while computers come and go with no one in charge, is the invention.

The field met for the first time as a field at the [International Workshop on Peer-to-Peer Systems](https://web.archive.org/web/20011115021530id_/http://www.cs.rice.edu:80/Conferences/IPTPS02/), IPTPS, at the MIT Faculty Club in Cambridge, Massachusetts, on 2002 March 7 and 8. Its organizers had planned to invite 35 people for a day and a half; 99 papers were submitted, and they scaled up to 50 authors and 32 position papers, 26 of them presented.

One of those papers took up the third thing the machine room had provided, which was trust. John Douceur of Microsoft Research asked what happens when one participant in such a system pretends to be many, and called it a Sybil attack:

> This paper shows that, without a logically centralized authority, Sybil attacks are always possible except under extreme and unrealistic assumptions of resource parity and coordination among entities.
>
> *John R. Douceur, ["The Sybil Attack"](https://www.microsoft.com/en-us/research/wp-content/uploads/2002/01/IPTPS2002.pdf), IPTPS 2002*

A system with no center, then, can't be made safe from fake participants outright. It can only make them expensive. Every DHT that has run on the open internet since has run under that result, and the hardening described further on is the record of living with it.

#### The paper

One of the accepted papers came from New York University: "Kademlia: A Peer-to-peer Information System Based on the XOR Metric," by Petar Maymounkov, a graduate student at NYU's Courant Institute, and David Mazières, an assistant professor there since 2000 whose earlier work included the Self-certifying File System and Tangler, a censorship-resistant publishing system. It was accepted on 2002 February 4. Its idea fits in one sentence:

> Given two 160-bit identifiers, x and y, Kademlia defines the distance between them as their bitwise exclusive or (XOR) interpreted as an integer, d(x, y) = x ⊕ y.
>
> *Petar Maymounkov and David Mazières, ["Kademlia: A Peer-to-peer Information System Based on the XOR Metric"](https://pdos.csail.mit.edu/~petar/papers/maymounkov-kademlia-lncs.pdf), 2002*

Everything else follows from that choice. XOR distance is symmetric, the same from either end, so a node learns useful contacts from the queries it receives, not only from the ones it sends. It is unidirectional: for any point and any distance there is exactly one other point at that distance, so "all lookups for the same key converge along the same path, regardless of the originating node." And because a lookup can go to any node in the right part of the space, a node can ask several at once, α of them, and route around the ones that don't answer instead of waiting for them to time out.

Each node keeps its contacts in lists the paper calls k-buckets, one for each range of distance, and when a list is full it keeps the old contacts that still answer and drops the newcomer. The reason was measured, not assumed:

> This preference for old contacts is driven by our analysis of Gnutella trace data collected by Saroiu et. al. [4]. Figure 3 shows the percentage of Gnutella nodes that stay online another hour as a function of current uptime. The longer a node has been up, the more likely it is to remain up another hour.
>
> *Maymounkov and Mazières, Kademlia, 2002*

The same rule made the routing table hard to flood: "One cannot flush nodes' routing state by flooding the system with new nodes." The paper defined four messages, PING, STORE, FIND_NODE, and FIND_VALUE, and proposed numbers that fit the internet of 2001: buckets of k = 20, lookups α = 3 wide, contacts refreshed hourly, stored values expiring after 24 hours. Maymounkov's talk at NYU that April noted that a node simply leaving needed no action at all, which was "Very useful for modem connections that may disconnect multiple times during a long online session."

The workshop's proceedings filed the paper under "Miscellaneous," and the workshop's report, which describes its 26 presentations, names none of the papers in that group, so the paper that became the most widely deployed DHT appears to have been accepted without being presented there. The revised version for Springer's proceedings, typeset on 2002 April 11, said plainly what it was for: "For Kademlia's current application (file sharing), we also require the original publisher of a ⟨key,value⟩ pair to republish it every 24 hours."

Where the name came from, Maymounkov wrote in 2013, with a hedge:

> Where does the word "kademlia" come from? What I know is—it is a Turkish word for a "lucky man" and, more importantly, is the name of a mountain peak in Bulgaria.
>
> *Petar Maymounkov, ["Kademlia—my biggest contribution by far"](https://web.archive.org/web/20130322031029id_/http://www.maymounkov.org:80/kademlia), 2013 March 17*

The Turkish dictionary defines *kademli* as auspicious. The peak, Golyam Kademliya, stands 2,275 meters high in Bulgaria's Balkan Mountains. Why the authors chose the word is not on record.

#### The author ships it first

The application the revised paper mentioned already existed. On 2002 February 20, sixteen days after the acceptance, the project's page at NYU announced:

> The first real-life application of KADEMLIA is the content sharing software VARVAR. VARVAR currently consists of a Java implementation of a superset of KADEMLIA, and a distributed downloading algorithm by Jed McCaleb, which algorithm is also the core of http://www.EDonkey2000.com's file sharing client.
>
> *[Kademlia project page](https://web.archive.org/web/20020604232531id_/http://kademlia.scs.cs.nyu.edu:80/), NYU, 2002 February 20*

Maymounkov released VARVAR 0.1.0 on 2002 May 20, "Basic, first beta release. Contains bare bones implementation of Kademlia and a complete implementation of EDonkey2000's Multi-Source Transfer Algorithm." It ran in a browser at `localhost:8888`, its download page listed its platforms as "Windows 98/NT/2000/XP/ME/PhD," and its forum had 202 registered users by August, with sections in English, German, French, Polish, Bulgarian, and Spanish. Its home page imagined more than file sharing, a "PEER WEB" of "common users who can not only retrieve information (e.g. browse web-sites) but also publish rich content of their own." VARVAR was small and short-lived, but the Java implementation of Kademlia it was built on, copyright Petar Maymounkov 2002, is credited in the source of eMule's Kademlia network to this day.

### File sharing puts it to work

#### Overnet

eDonkey's site announced the new network, Overnet, on 2002 June 18, and opened its public beta on July 19:

> So at long last I think Overnet is ready to be tested by many people. Overnet is the new serverless version of the donkey. It uses the same download mechanism but you no longer have to try and connect to a server.
>
> *eDonkey2000 news, ["Overnet public beta"](https://web.archive.org/web/20060821140907id_/http://www.edonkey2000.com:80/archive.html), 2002 July 19*

Overnet's About page thanked Petar Maymounkov first among its acknowledgments. Its own pages never used the word Kademlia, only "distributed hashtable," and it changed the design to fit eDonkey: 128-bit identifiers, from the MD4 hash family eDonkey already used, with UDP for searching and publishing and eDonkey's multi-source download underneath. By December eDonkey's news page was urging its users to switch, and in January 2003 the eDonkey client became a hybrid of both networks, "the product of a donkey and some sort of jellyfish," in the announcement's words. On the same day Overnet's beta opened, 2002 July 19, a Python library "of the Kademlia flavor" called Khashmir was registered on SourceForge. It would become BitTorrent's DHT.

#### Berkeley, February 2003

The second IPTPS met at the Claremont Hotel in Berkeley on 2003 February 20 and 21, with Mazières on its program committee, and the field's research and its first deployment were on the same program. Freedman and Mazières presented Coral, a design built on what they called a "distributed sloppy hash table," and asked a question in its introduction:

> For example, can DHTs be used to implement file-sharing, by far the most popular peer-to-peer application?
>
> *Michael J. Freedman and David Mazières, ["Sloppy hashing and self-organizing clusters"](https://www.cs.princeton.edu/~mfreed/docs/coral-iptps03.pdf), IPTPS '03*

The next paragraph opened, "Thus far, the answer to these questions is no." On Friday morning, in a session of invited talks, Jed McCaleb gave ["Overnet: a Real World Peer to Peer application."](https://web.archive.org/web/20030401225107/http://iptps03.cs.berkeley.edu:80/program.html) At the same workshop, Ranjita Bhagwan, Stefan Savage, and Geoffrey Voelker presented a measurement of Overnet itself, which saw 70,000 to 90,000 distinct hosts a day, with two observations: "To our knowledge, Overnet is the only widely deployed DHT-based peer-to-peer network," and, because it was closed source, "to perform our availability measurements we had to reverse engineer various aspects of the Overnet protocol." Mazières recalled the invitation eighteen years later: "I'd invited him to give a keynote at a workshop on peer-to-peer systems many years before."

Overnet's end came from outside the code. In September 2005, MetaMachine's president [told a Senate committee](https://www.judiciary.senate.gov/imo/media/doc/yagan_testimony_09_28_05.pdf) that the company could not afford to fight the record industry in court and would convert its users to a licensed service. A year later, both sites were replaced with [a notice](https://web.archive.org/web/20061004012538id_/http://edonkey2000.com:80/): "The eDonkey2000 Network is no longer available." The network, which needed no one's permission to run, kept running. Researchers counted 45,000 to 80,000 Overnet peers online at once from October 2007 to February 2008, many of them computers infected by the Storm Worm, whose botnet had adopted the Overnet protocol to pass its commands.

#### eMule's Kad

eMule, an open-source client for the eDonkey network, built its own Kademlia instead of joining Overnet. A developer named Barry Dunne began in 2003 with a client meant to be compatible with Overnet, and the developer who finished it, who signs as Unknown1, explained why the team changed course:

> I studied the Overnet network very hard and created a Overnet compatable eMule client. (Minus lowID support).. After looking at it very hard, I saw some issues with the Overnet protocol that I didn't like. With the network not being ours, I also wouldn't be able to change it without breaking Overnet protocol.. So, we as a team decided to do our own protocol with a modified form of Kademlia..
>
> For those that understand Kademlia, the concept looks just fine on paper. (Check Kademlia Documentation for technical interests)
> But in a pratical enviroment, the paper doesn't hold very well..
>
> *Unknown1, ["eMule v.40f is available"](https://web.archive.org/web/20031225025359id_/http://www.emule-project.net:80/home/perl/news.cgi?l=1&cat_id=&b=0), eMule project news, 2003*

Every source file of eMule's Kad carries Dunne's 2003 copyright above a second notice: "This work is based on the java implementation of the Kademlia protocol," credited to Maymounkov, 2002. eMule 0.42 opened Kad to everyone on 2004 February 27, and it became the largest Kademlia network of its decade: 980,000 peers online at once in June 2005, by Daniel Stutzbach and Reza Rejaie's measurement, and 3 to 4.3 million distinct peers in each full crawl by Moritz Steiner, Taoufik En-Najjary, and Ernst Biersack in 2006. Because it was open source, it became the field's laboratory, "the first widely deployed open-source peer-to-peer system relying on a DHT," in Steiner's words, and the research changed the code: in 2008 eMule limited how many contacts from one /24 network could enter a routing table, "supposed to make routing attacks against kad more difficult / resource-intensive," and in 2009 it credited a lookup fix to researchers at the University of Minnesota. eMule's community releases and aMule still ship Kad in 2026.

#### BitTorrent's two DHTs, fifteen days apart

Andrew Loewenstern, who signs as drue, had worked on Mojo Nation and on BitTorrent, and started Khashmir in the summer of 2002 "after making the first Mac BitTorrent clients." In 2015 he told TorrentFreak where it began:

> Aaron Swartz, 15 at the time, circulated a one page implementation of the Chord algorithm and I was struck by its simplicity
>
> *Andrew Loewenstern, ["BitTorrent's DHT Turns 10 Years Old"](https://torrentfreak.com/bittorrents-dht-turns-10-years-old-150607/), TorrentFreak, 2015 June 7*

"Kademlia was the first DHT paper that really clicked with me and seemed like it might work in the real world." [Aaron Swartz](https://en.wikipedia.org/wiki/Aaron_Swartz) made his first commit to Khashmir two days after its initial revision, and the project's home page is signed "Aaron Swartz, drue." Khashmir first spoke XML-RPC, then on 2003 January 16 "finally settled on bencode rpc over Airhook," the ancestor of the KRPC protocol BitTorrent's DHT speaks today, in a Khashmir file already called `krpc.py`. Its home page described it as "based on Kademila and written in Python." The misspelling survives in BitTorrent's specification.

Two teams finished at the same time without coordinating. [Paul Gardner](https://github.com/parg), who signs as parg, wrote the Azureus client's DHT, with source files dated from 2005 January 11, "from scratch," as he recalled: "there weren't any libraries out there I could use, so had to figure out which kind of DHT to use (Kademlia) etc." Azureus 2.3.0.0, released 2005 May 2, shipped it as a "Distributed Database," with node identifiers derived from the SHA-1 of each node's address and port, values stored on 20 nodes, and the first BitTorrent magnet links. Fifteen days later, on 2005 May 17, BitTorrent 4.1.0 shipped Loewenstern's work:

> While it is called trackerless, in practice it makes every client a lightweight tracker. A clever protocol, based on a Kademlia distributed hash table or "DHT", allows clients to efficiently store and retrieve contact information for peers in a torrent.
>
> *BitTorrent, Inc., ["BitTorrent Goes Trackerless"](https://web.archive.org/web/20050520004625id_/http://www.bittorrent.com:80/trackerless.html), 2005 May*

"I was in testing and about to release it when Azureus launched theirs," Loewenstern said. BitTorrent's code used buckets of 8 where the paper proposed 20, four parallel requests where it proposed 3, and stored each value on three nodes. The two DHTs spoke different message formats, chose identifiers by different rules, and could not reach each other, and they never merged. Version 4.2.0, on 2005 November 21, was the first stable release with BitTorrent's.

#### Clients join the mainline

The community called BitTorrent's official client "mainline," and its DHT became the mainline DHT as other clients joined it:

- **BitComet** 0.59, 2005 June 8.
- **µTorrent** 1.2, by Ludvig Strigeus, 2005 November 9, with "Mainline compatible DHT."
- **KTorrent** 2.0, with Joris Guisson's own implementation, 2006 August 8.
- **libtorrent**, by [Arvid Norberg](https://github.com/arvidn), first DHT commit 2006 August 1, released in 0.11 that October, and through it **qBittorrent** 0.7.0, by Christophe Dumez, on 2006 October 13, and **Deluge** that December.
- **rTorrent's** libTorrent, by [Jari Sundell](https://github.com/rakshasa), from a patch by Josef Drexler, 2007 November 28.
- **Transmission** 1.70, 2009 June 4, on [Juliusz Chroboczek](https://www.irif.fr/~jch/)'s `dht` library, first released that May as "the variant of the Kademlia Distributed Hash Table (DHT) used in the Bittorrent network (``mainline'' variant)."
- **Azureus**, through mlDHT, a plugin by Damokles and [The 8472](https://github.com/the8472) "which allows your Azureus to connect to the alternative DHT developed by the Mainline client," by 2008.

Deluge's source shows the courtesy of the time. Until December 2006 it carried a comment, "Wait for answers about what to do with the router.*torrent.com's...," before it used the bootstrap servers of BitTorrent, µTorrent, and BitComet.

The specification itself is older than its number. An archived page on bittorrent.org shows it on 2006 March 30, nearly word for word as it reads now, opening with a phrase Freedman and Mazières had used for Coral:

> BitTorrent uses a "distributed sloppy hash table" (DHT) for storing peer contact information for "trackerless" torrents. In effect, each peer becomes a tracker.
>
> *Andrew Loewenstern and Arvid Norberg, [BEP 5: DHT Protocol](https://www.bittorrent.org/beps/bep_0005.html)*

The next sentence says the protocol "is based on Kademila." It became BEP 5 in early 2008, stamped "Created: 31-Jan-2008" like the other founding BEPs. Its reference cites the paper's workshop version, by "Peter Maymounkov." Norberg joined Loewenstern as an author in 2013, and the BEP's status moved from Draft to Accepted on 2017 January 12, nearly twelve years after the protocol shipped.

#### Gnutella's Kademlia

LimeWire, a Gnutella client, added a Kademlia of its own around 2007, called Mojito:

> Mojito is the name of LimeWire's Kademlia implementation. The Mojito DHT is a general purpose DHT and not specific to the Gnutella Network or the LimeWire client.
>
> *LimeWire wiki, ["Mojito"](https://web.archive.org/web/20080305074633id_/http://wiki.limewire.org:80/index.php?title=Mojito), captured 2008 March 5*

LimeWire used it to find more sources for a file and to reach computers behind firewalls. Its design notes are candid about the gap between paper and practice: Kademlia "is however a bit tricky and non-trivial to implement because there are many little details that are not written down and, or people haven't even thought about." Mojito's oldest code lives in the package `de.kapsi.net.kademlia`, the namespace of [Roger Kapsi](https://github.com/rkapsi), who later wrote the Ardverk DHT. Unlike eMule's Kad, which users could switch off, LimeWire's DHT participation was controlled by a setting the company could change remotely. In 2009 [Raphael Manfredi](https://github.com/rmanfredi)'s gtk-gnutella implemented a DHT compatible with Mojito and joined the same network, moving its searches for files by hash off Gnutella's flooding, as its [changelog](https://github.com/gtk-gnutella/gtk-gnutella/blob/devel/ChangeLog) put it: "They are now performed through the DHT, which has the suitable topology to do so efficiently." It turned the DHT on by default in March 2010 and runs it still.

### An open network, at scale

#### Hardening, 2009 to 2016

The DHTs were open to anyone, and the research of the late 2000s showed what Douceur's result meant in practice. In 2009 a University of Washington team built Vanish, which made messages self-destruct by scattering key shares across the Vuze DHT, as Azureus was then called; within months, a team from Michigan, Princeton, and Texas showed it could recover keys for more than 99% of Vanish messages by running many fake nodes, at a cost of $5,900 a year against Vanish's estimate of $860,000. In 2012, Liang Wang and Jussi Kangasharju of the University of Helsinki counted around 300,000 such nodes in the mainline DHT itself.

Azureus had tied node identifiers to addresses from its first release. The mainline DHT came to it through Norberg, who drafted the idea in libtorrent on 2010 December 11, and it became BEP 42:

> Specifically the attack this extension intends to make harder is launching 8 or more DHT nodes with node-IDs selected close to a specific target info-hash, in order to become the main nodes hosting peers for it. Currently this is very easy to do and lets the attacker not only see all the traffic related to this specific info-hash but also block access to it by other peers.
>
> *Arvid Norberg, [BEP 42: DHT Security extension](https://www.bittorrent.org/beps/bep_0042.html), 2014*

A plain hash of the address wasn't enough, the BEP explains, because "an entities control over the DHT key space grows linearly with its control over the IP address space," so the scheme mixes a masked address with a random byte. BitTorrent's own bootstrap server began refusing nodes with invalid identifiers in December 2013, which Norberg described as "one step in the preparations we're making for BitTorrent Chat, which will rely on the DHT and benefits from having a DHT that's harder to eavesdrop and scrape."

Other networks arrived at the same defense on their own. eMule capped the contacts it accepts from one /24 network in 2008, Mojito counted contacts from the same network per bucket, and Ethereum's node discovery and IPFS later set similar limits per subnet.

The mainline DHT grew new abilities over the same years, each specified in a BEP by the people who needed it:

- **BEP 32**, IPv6, by Chroboczek (2009): a second DHT for IPv6, run beside the IPv4 one.
- **BEP 33**, scrapes, by The 8472 (2010): counting a torrent's seeds and peers from the DHT.
- **BEP 43**, read-only nodes, by Norberg and Steve Austin (2014), for phones and for BitTorrent's Bleep messenger.
- **BEP 44**, arbitrary data, by Norberg and [Steven Siloti](https://github.com/ssiloti) (drafted 2011, a BEP from 2014): signed values anyone can store, first with RSA-2048 signatures and from 2013 with ed25519.
- **BEP 45**, multiple addresses, by The 8472 (2015), from "practical experience operating such a node with 256+ IPv4 and IPv6 addresses."
- **BEP 46**, mutable torrents, by [Luca Matteis](https://github.com/lmatteis) (2016): torrents that update through BEP 44.
- **BEP 51**, infohash sampling, by The 8472 (2016): a way for indexers to ask a node which torrents it holds.

#### Indexing the DHT

Anyone can join the DHT, and every node hears the questions that pass through it. An info hash in a `get_peers` query is a torrent someone wants, and the metadata extension that makes magnet links work will fetch that torrent's name and file list from the swarm. Put together, those two facts are enough to build a search engine with nothing behind it but the DHT.

Researchers showed it first. In 2010 Scott Wolchok and J. Alex Halderman of the University of Michigan [crawled the Vuze DHT](https://www.usenix.org/legacy/event/woot10/tech/full_papers/Wolchok.pdf) and built an index of "over one million torrents in under two hours using a single desktop PC." Over 16 days the same crawl recorded "7.9 million IP addresses downloading 1.5 million torrents," and they concluded that tracking through the DHT "will not help users hide their activities." The DHT answers "who else has this?" for anyone who asks, including someone who is only listening.

Public indexes followed, and since 2017 anyone can run one: [magnetico](https://github.com/boramalper/magnetico), by Bora M. Alper, describes itself as an "Autonomous (self-hosted) BitTorrent DHT search engine suite," and [bitmagnet](https://github.com/bitmagnet-io/bitmagnet) is a current one. Researchers use the same method to study what the DHT carries: [MagnetDB](https://arxiv.org/abs/2501.09275), published in 2025, catalogued 28,606,694 torrents discovered through the DHT between December 2018 and September 2024.

The early method was costly for everyone else on the network, and The 8472 wrote BEP 51 to replace it:

> DHT indexing already is possible and done in practice by passively observing ``get_peers`` queries. But that approach is inefficient, favoring indexers with lots of unique IP addresses at their disposal. It also incentivizes bad behavior such as spoofing node IDs and attempting to pollute other nodes' routing tables.
>
> *The 8472, [BEP 51: DHT Infohash Indexing](https://www.bittorrent.org/beps/bep_0051.html), 2016*

A passive indexer runs as many nodes as it can, with IDs spread across the whole space, so that as many questions as possible pass through it: the same fake-node pattern BEP 42 was written against. BEP 51 lets an indexer ask instead. A new query, `sample_infohashes`, returns a random sample of the info hashes a node is storing, how many it holds in all, and an interval of up to six hours before the node will give a new sample. With it, "a single node should be able to survey the entire DHT within a few hours without having to resort to non-compliant behavior." Ordinary clients only answer the query. The BEP expects "a few specialized indexers in the network use it as building block to create and curate a database of available torrents and then make it available to endusers through other means, e.g. as a web service or through torrent feeds." libtorrent has answered it since 2017.

#### Finding the first node

A DHT client starting for the first time knows no one, so it needs a first address. BitTorrent 4.1.0's torrent maker filled in `router.bittorrent.com:6881`, and the specification asked creators not to make that a habit: "Please do not automatically add "router.bittorrent.com" to torrent files or automatically add this node to clients routing tables." For years that host simply ran an ordinary DHT node, which Norberg described in 2013 when BitTorrent, Inc. rewrote and open-sourced it:

> Since the default routing table size is 8 nodes per bucket, half of all requests to the bootstrap would get the same 8 nodes handed back to it. At several thousand requests per second, this would effectively DDoS any poor node that happened to end up in its routing table.
>
> *Arvid Norberg, ["DHT Bootstrap Update"](https://engineering.bittorrent.com/2013/12/19/dht-bootstrap-update/), BitTorrent Engineering Blog, 2013 December 19*

Chroboczek added Transmission's bootstrap host in 2009 with a comment that states the ethic: "We really don't want to abuse our bootstrap nodes. Be glacially slow." He also wrote `dht-bootstrap`, a node that keeps only a window of recently reachable nodes, from an idea of Greg Hazel's. libtorrent got its own default node, `dht.libtorrent.org:25401`, in 2016, which Norberg tuned to run "on a low-end machine." Volunteers fill gaps: Steven Siloti started a node for the IPv6 DHT "years ago," and asked in 2024 that qBittorrent not add it, since "It's on a tiny VPS so it probably can't handle the amount of traffic qBittorrent would send." Others today include eQualitie's `router.bt.ouinet.work` and ftorrent's own [`dht.ftorrent.com`](https://github.com/zootella/ftorrent/blob/master/open/dht/README.md). BitTorrent's original routers, `router.bittorrent.com` and `router.utorrent.com`, still resolve in DNS but did not answer DHT queries in October 2026.

#### How big

Every count of the mainline DHT is an estimate, made by crawling part of it and inferring the rest. Scott Crosby and Dan Wallach found a million live nodes in each of BitTorrent's two DHTs in 2007. Raul Jimenez and colleagues at KTH found over 3 million in 2009 and cited estimates up to 9.5 million in 2011. Wang and Kangasharju, crawling for two and a half years, argued that earlier crawlers built on libtorrent had seen only a quarter to a third of the network, and reported in 2013:

> MLDHT is the largest P2P system today with 15–27 million concurrent users online.
>
> *Liang Wang and Jussi Kangasharju, ["Measuring Large-Scale Distributed Systems: Case of BitTorrent Mainline DHT"](https://www.cs.helsinki.fi/u/lxwang/publications/P2P2013_13.pdf), IEEE P2P 2013*

They also estimated that roughly 10 million users joined and left each day. No academic study has measured it since. The newest figure is commercial and measures something else: IPinfo counted 90,314,049 distinct IP addresses seen on the DHT over the 30 days before 2026 December 3, which counts addresses that change, not computers online at once.

### What it became

#### Into the data center

The idea then travelled in the direction few technologies do, from people's homes into the machine rooms of large companies. In 2007 Amazon described Dynamo, a storage system behind its own services. Its data is "partitioned and replicated using consistent hashing," and its survey of earlier work begins with the networks this history began with: "The first generation of P2P systems, such as Freenet and Gnutella, were predominantly used as file sharing systems." It goes on through Pastry and Chord, and then places itself among them:

> Dynamo can be characterized as a zero-hop DHT, where each node maintains enough routing information locally to route a request to the appropriate node directly.
>
> *Giuseppe DeCandia and colleagues, ["Dynamo: Amazon's Highly Available Key-value Store"](https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf), SOSP 2007*

It could do without the steps of a lookup, and without much else, because of where it ran: "Dynamo is used only by Amazon's internal services. Its operation environment is assumed to be non-hostile and there are no security related requirements such as authentication and authorization." Two years later Avinash Lakshman, one of Dynamo's authors, and Prashant Malik described [Cassandra](https://www.cs.cornell.edu/projects/ladis2009/papers/lakshman-ladis2009.pdf), built at Facebook, which "partitions data across the cluster using consistent hashing." Finding a computer in several steps, and not trusting it once found, are the two things that make a DHT hard on the open internet, and they are the two things a company can leave out inside its own walls.

#### Kademlia beyond BitTorrent

Kademlia became the default way to build a network with no center, and the networks built on it describe it in their own terms. IPFS's DHT descends through Coral, which Mazières co-wrote in 2004, and the IPFS paper of 2022 describes its changes "Based on our practical experiences with the live network"; Maymounkov himself joined Protocol Labs, the company behind IPFS, as a research scientist in 2020. Ethereum's node discovery uses it, and Felix Lange wrote its rationale in 2019: "We believe that most issues with simple Kademlia can be overcome by careful programming and the benefits of a simple design outweigh the cost and risks of maintaining a more complex system." Tox, Jami's OpenDHT, which began from Chroboczek's `dht`, and Holepunch's HyperDHT use it too. Not everyone stayed: I2P switched its Kademlia off in 2006 ("Kademlia just wouldn't work. It was a nice idea, but not for a hostile and fluid environment," as its developer jrandom put it), and Storj removed it in 2019.

The mainline DHT itself carries more than torrents now. BitTorrent Sync used a DHT to find peers in 2013, and since 2023 [Nuh](https://nuh.dev/)'s Pkarr has stored signed DNS records in the mainline DHT through BEP 44, so that a public key can act as a domain name with no registrar.

#### What lasted

Andrew Loewenstern, asked in 2015 what he would change, deferred to BitTorrent's author:

> There are a couple of BEPs (Bittorrent Enhancement Proposal) for addressing some design decisions but as [BitTorrent creator] Bram Cohen says, 'the DHT works,' so I'd rather go make something else cool.
>
> *Andrew Loewenstern, TorrentFreak, 2015 June 7*

Measured by citations, Kademlia trails the designs it followed: Semantic Scholar counted 3,763 on 2026 December 3, against 12,026 for Chord, 8,113 for Pastry, and 7,615 for CAN. Measured by use, it leads them all. "All widely deployed structured overlay networks used in the Internet today (i.e. BitTorrent, OverNet and eMule)" were based on it, two researchers in Karlsruhe [wrote in 2007](https://telematics.tm.kit.edu/publications/Files/267/SKademlia_2007.pdf), and so are the largest built since.

The paper filed under "Miscellaneous" in 2002 had, by Maymounkov's 2013 count, been "picked up by various communities at an unprecedented speed," and its algorithm, with the paper's numbers adjusted and its details filled in by people who ran it, holds tens of millions of computers together today. Its authors went on to other work that grew from the same years. Maymounkov finished a PhD at MIT, joined Protocol Labs, and now works on Project Thruput with Mazières. Mazières moved to Stanford, where he is a professor of computer science, and in 2014 co-founded the Stellar Development Foundation with Jed McCaleb, who had approached him about it that June. McCaleb, after eDonkey and Overnet, also co-founded Ripple, and in 2021 founded Vast, a company building space stations, where he is board chair. The misspelling of the paper's name found on Khashmir's home page in 2003 is still in the first paragraph of BEP 5.

## A real DHT node, built for learning

This part teaches by running. For this article we wrote a mainline DHT node of our own, for one purpose, which is learning how the DHT works: [thirteen short files of Python](https://github.com/zootella/ftorrent/tree/master/docs/research/dht) that use nothing beyond Python's standard library. It is not a model of a node, and it is not simplified. It is a complete, modern node that takes full part in the real network. It joins the DHT every BitTorrent client is on, finds the peers for a torrent, announces, and answers other nodes' questions, and we tested it against libtorrent 2.1.1, the code inside qBittorrent and Deluge and the code that answers at `dht.ftorrent.com`. Where the specification, BEP 5, and today's practice differ, the node follows practice, which here means libtorrent. What makes it a node for learning is its size and its comments: fewer than 2,000 lines, tests included, with a comment beside nearly every line, written to be read by a programmer who may never have used Python.

Each section below explains one idea, gives you something to type that shows the idea happening on your own computer, names the file of ours that does it, and links the file in libtorrent that does the same job. Read with a terminal open beside the page. By the end you will have watched every part of the DHT work, and libtorrent's code will hold no surprises about the protocol.

### A node to learn from

#### Getting the node

You need [Python 3](https://www.python.org/), version 3.9 or later, and [git](https://git-scm.com/). There is nothing to install or build. The commands here are written `python3`, as macOS and Linux name it; on Windows the same program is usually `python` or `py`. The code comes from two places:

- Our node is in ftorrent's repository, [github.com/zootella/ftorrent](https://github.com/zootella/ftorrent), in the folder [`docs/research/dht`](https://github.com/zootella/ftorrent/tree/master/docs/research/dht).
- libtorrent is its author Arvid Norberg's repository, [github.com/arvidn/libtorrent](https://github.com/arvidn/libtorrent), and its DHT is the folder [`src/kademlia`](https://github.com/arvidn/libtorrent/tree/v2.1.1/src/kademlia). We link its files as they were at release 2.1.1.

Get both, side by side:

<div class="breakout">

```
git clone https://github.com/zootella/ftorrent.git
git clone --branch v2.1.1 --depth 1 https://github.com/arvidn/libtorrent.git
```

</div>

The second command fetches libtorrent at that one release, without its history. You run only our node. libtorrent is there to read, and if you'd rather not download it, every libtorrent file this article names is also a link that opens it on GitHub, as is every file of ours.

```
cd ftorrent/docs/research/dht
python3 test.py
```

That runs the node's tests, which need no network and take ten seconds:

```
...........................................
----------------------------------------------------------------------
Ran 43 tests in 9.556s

OK
```

Several of those tests build a whole DHT of a hundred or two hundred nodes inside the one program and check that it behaves, and a later section runs that experiment at larger sizes.

The files, from the bottom up:

- [`library.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/library.py): small helper functions with no knowledge of the DHT, such as random bytes, hashes, and packing an IP address into bytes.
- [`bencode.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/bencode.py): the format every message is written in.
- [`node_id.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node_id.py): IDs and the distance between them.
- [`msg.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/msg.py): the messages, written and read.
- [`rpc_manager.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/rpc_manager.py): the questions a node is waiting on answers to.
- [`routing_table.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/routing_table.py): the nodes a node knows.
- [`traversal_algorithm.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/traversal_algorithm.py): the lookup.
- [`dht_storage.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht_storage.py): the peers a node stores for others, and the tokens that guard them.
- [`dos_blocker.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dos_blocker.py): a limit on how much one address can ask.
- [`node.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node.py): the node, made of the parts above.
- [`dht.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht.py): the program you run, and the only file that touches the network.
- [`simulate.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/simulate.py): a DHT of many nodes in one program, with no network at all.
- [`test.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/test.py): the tests.

Several are named after the file in libtorrent's `src/kademlia` folder that does the same job. The sample output in this article is from our own runs, with two changes. Every IP address is replaced by one from the ranges reserved for documentation, such as `203.0.113.50` for our own. And where a lookup on the real network lists other people's nodes, each ID keeps the leading bits it shares with the lookup's target, which are the subject, and the rest of its digits are replaced with random ones. On your screen you see real ones. A line of `...` marks output left out for length.

#### What has to be built

A tracker is a table. Its keys are info hashes, the 20-byte SHA-1 hashes that name torrents, and under each is a list of peers: the IP addresses and ports of the computers sharing that torrent right now. A client asks the tracker for a torrent's list and adds itself to it. The table is small and simple, and it sits on one computer.

The DHT is the same table held by no one. Every client keeps a small piece of it. For that to work, three things must be true, and the rest of this part is how each is made true:

- For any torrent, everyone must agree on which few computers hold its list, without asking anyone. The answer is a way of measuring distance between numbers.
- A client that knows only a few hundred of the network's millions of computers must be able to find those few. The answer is the routing table, and the lookup that uses it.
- The table must stay correct while computers join and leave by the thousands every minute, with nobody in charge and some participants dishonest. The answer is a set of small habits: checking on the nodes you know, letting stored peers expire, and believing only what a node can prove.

A computer taking part is called a node. A peer is a computer sharing a particular torrent. Every BitTorrent client is both: a node in the DHT, on a UDP port, and a peer in each of its torrents, usually on the TCP port of the same number. The DHT stores peers and is made of nodes.

### The parts of a node

#### IDs and distance

Every node picks an ID, a 160-bit number. A torrent's info hash is also a 160-bit number. Kademlia treats them as the same kind of thing, points in one space of numbers from 0 to 2<sup>160</sup> − 1, and defines the distance between any two points as their XOR: write both in binary, compare them bit by bit, write 1 where they differ and 0 where they match, and read the result as a number.

```
python3 dht.py distance random random
```

<div class="breakout">

```
a        15e400c5d6318b0fef1cdb1cd0acc8f8fa4efe0e
b        1cbad3b7290004284e0fa269277685b8a97f3f70
a xor b  095ed372ff318f27a1137975f7da4d405331c17e

a        00010101 11100100 00000000 11000101 ...
b        00011100 10111010 11010011 10110111 ...
a xor b  00001001 01011110 11010011 01110010 ...

The first 4 bits match and the next differs, so the distance is a 156-bit number,
and each would keep the other in bucket 4 of its routing table.
```

</div>

Run it a few times. Two random IDs usually differ in their first bit or two, because half of all IDs differ from yours in the first bit, a quarter match the first and differ in the second, and so on. The size of the distance is set almost entirely by how many leading bits the two IDs share: every additional shared bit halves it. Being close means sharing a long prefix. You can give the command two IDs of your own in place of the word `random`.

This distance has nothing to do with geography or with the network. Two computers on one desk are usually far apart, and a node's closest neighbors are scattered across the world. Distance does one job: for any info hash, it ranks every node in the network from closest to farthest, and everyone who computes the ranking gets the same one. The mainline DHT's rule is that a torrent's list of peers is held by the 8 nodes whose IDs are closest to its info hash. No one assigns them the job, and they don't know in advance that they have it. A peer announcing the torrent and a peer looking for it both go looking for the nodes closest to the same number, and so arrive at the same nodes.

XOR was the idea of the Kademlia paper, and two of its properties do real work later. It is symmetric: the distance from a to b is the distance from b to a, so when a node hears from you, you are exactly as interesting to it as it is to you. And for any point and any distance there is exactly one other point at that distance, so there is never a tie for closest and lookups for one target converge on the same nodes whichever direction they come from.

In [`node_id.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node_id.py) an ID is a plain Python number, the distance is `a ^ b`, and closer is `<`. libtorrent's is [`node_id.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node_id.cpp).

#### Messages

Nodes talk in single UDP packets. Each packet holds one message, a dictionary written in bencoding, the same format a `.torrent` file uses. Send one node one message and look at both:

```
python3 dht.py ping dht.libtorrent.org:25401
```

```
sent 65 bytes to 198.51.100.28:25401
d1:ad2:id20:k.D)?\.........D+\..e1:q4:ping1:t2:O.1:v4:FF..1:y1:qe
    a:
        id: 20 bytes, 6baf44293f5c0cece59c1605d3f81c442b5c8dff
    q: ping
    t: 2 bytes, 4f8e
    v: 4 bytes, 46460001
    y: q

received 68 bytes from 198.51.100.28:25401 after 135 milliseconds
d2:ip6:..q2..1:rd2:id20:.......vZ.c3...f2..Te1:t2:O.1:y1:r1:v4:LT..e
    ip: 6 bytes, cb007132edf1
    r:
        id: 20 bytes, 1c11e01be8e78d765a2e63339fc99a66320db754
    t: 2 bytes, 4f8e
    y: r
    v: 4 bytes, 4c540102

A reply from the node with ID 1c11e01be8e78d765a2e63339fc99a66320db754.
It saw our ping arrive from 203.0.113.50:60913.
```

The line of text under each count is the packet exactly as it crossed the network, with a dot for each byte that isn't a printable character. Bencoding has four kinds of value. `4:ping` is a string of 4 bytes. `i42e` would be the number 42. `l` begins a list and `d` a dictionary, each ended by `e`. So the query reads: a dictionary, whose key `a` is a dictionary holding `id`, 20 bytes; whose `q` is `ping`; and so on.

Every message has a `y`. A query, `y` of `q`, names a method under `q` and carries its arguments under `a`, always including the sender's ID. A reply, `y` of `r`, carries its answer under `r`, always including the answerer's ID. An error, `y` of `e`, carries a number and a sentence. The optional `v` says what software sent the message: `FF` here for our node, `LT` and a version for libtorrent.

UDP has no connections, so nothing ties a reply to its query except `t`, the transaction ID. The asker makes up two bytes, `4f8e` above, and the answerer copies them back. Our node keeps a list of the questions it is waiting on, and counts a reply only if it carries a transaction ID from that list and comes from the address the question went to. That check is the DHT's main protection against forged packets: a reply with the right `t` from the right address proves that the node at that address received our question. Anything else that claims to be a reply is dropped unread. A question still unanswered after 15 seconds is given up on, which is the only way to learn that a UDP packet, or the node it was sent to, is gone.

The reply above also holds an `ip` key, with our own address and port as the other node saw them. A computer behind a home router doesn't know its public address, and this is how a node learns it. A later section shows what the address is needed for.

The whole protocol is four queries:

- `ping`: are you there?
- `find_node`: which nodes do you know closest to this ID?
- `get_peers`: which peers do you have for this info hash, and which nodes do you know closest to it?
- `announce_peer`: I am a peer for this info hash, on this port.

[`bencode.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/bencode.py) encodes and decodes. [`msg.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/msg.py) writes messages and reads them, and its `read` checks the type and length of every field a stranger sent before anything else in the node sees it. [`rpc_manager.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/rpc_manager.py) is the list of open questions. libtorrent's counterparts are [`msg.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/msg.cpp) and [`rpc_manager.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/rpc_manager.cpp).

#### The routing table

A node can't know every other node. There are millions, and thousands come and go each minute. What each node keeps is a routing table: a few hundred nodes, chosen so that it knows many nodes near its own ID and a few everywhere else.

The table is a row of buckets. Bucket 0 is for nodes whose IDs differ from ours in the very first bit: half the network qualifies, and the bucket keeps a small sample. Bucket 1 is for nodes that match our first bit and differ in the second: a quarter of the network, and again a sample. Each bucket covers half as much of the network as the one before it, at half the distance. Far from our own ID the table is a sparse sample. Near our own ID, the ranges are so narrow that few nodes exist in them, and the table holds every one.

Join the network and watch a table form:

```
python3 dht.py
```

<div class="breakout">

```
    0.0  IPv4 listening on UDP port 55490, ID 6f5ad5639fdafc926080bd7392fafe093f819d50, 0 nodes remembered, 4 bootstrap hosts
    0.1  IPv4 lookup started: bootstrap 6f5ad5639fdafc926080bd7392fafe093f819d50
    0.4  IPv4 other nodes see us at 203.0.113.50
    0.4  IPv4 our ID is now 2df4a9e55d0b42f8a6c1907e2b34d58f6a1e0c05, made from that address
    0.4  IPv4 lookup started: bootstrap 2df4a9e55d0b42f8a6c1907e2b34d58f6a1e0c05
   10.1  IPv4 table: 65 nodes in 1 bucket: 65
   17.1  IPv4 lookup finished: bootstrap, asked 62 nodes, 29 never answered, 8 closest answered
   17.8  IPv4 lookup finished: bootstrap, asked 81 nodes, 40 never answered, 8 closest answered
   20.1  IPv4 table: 69 nodes in 1 bucket: 69
   30.2  IPv4 table: 81 nodes in 1 bucket: 81
```

</div>

The node started with a random ID and an empty table, asked the bootstrap hosts for nodes near itself, and ten seconds later knew 65 nodes. The lines about its address and a new ID are explained further on. Leave it running for a while. Every ten seconds it prints how many nodes each bucket holds. Press ctrl+c to stop it, and it prints the table bucket by bucket. Ours, after half an hour:

<div class="breakout">

```
IPv4 routing table of 2df4a9e55d0b42f8a6c1907e2b34d58f6a1e0c05
  bucket   0: 128 of 128 nodes,  68 good,  59 questionable,  1 bad,  93 with IDs that suit their addresses, 0 waiting
  bucket   1:  64 of  64 nodes,  47 good,  17 questionable,  0 bad,  56 with IDs that suit their addresses, 0 waiting
  bucket   2:  32 of  32 nodes,  11 good,  21 questionable,  0 bad,  26 with IDs that suit their addresses, 3 waiting
  bucket   3:  16 of  16 nodes,  16 good,   0 questionable,  0 bad,  16 with IDs that suit their addresses, 3 waiting
  bucket   4:   8 of   8 nodes,   8 good,   0 questionable,  0 bad,   8 with IDs that suit their addresses, 1 waiting
  bucket   5:   3 of   8 nodes,   3 good,   0 questionable,  0 bad,   2 with IDs that suit their addresses, 0 waiting
  bucket   7:   8 of   8 nodes,   8 good,   0 questionable,  0 bad,   2 with IDs that suit their addresses, 0 waiting
  bucket  17:   8 of   8 nodes,   8 good,   0 questionable,  0 bad,   5 with IDs that suit their addresses, 0 waiting
  bucket  18:   3 of   8 nodes,   2 good,   1 questionable,  0 bad,   2 with IDs that suit their addresses, 0 waiting
  bucket  19:   8 of   8 nodes,   7 good,   1 questionable,  0 bad,   2 with IDs that suit their addresses, 1 waiting
```

</div>

The four farthest buckets are full, at 128, 64, 32, and 16 nodes, and the nearest, numbers 17 to 19, hold this node's closest neighbors out of all the millions. The buckets between are still filling, since joining took the node from the far side of the network straight to its own neighborhood, and upkeep meets the middle distances a few nodes at a time. Buckets with nothing in them yet aren't printed. Four rules produce that shape.

**A bucket has a size.** BEP 5 gives every bucket 8 nodes, a number it calls k. The implementations that carry the network today, libtorrent and the library inside Transmission, give the four farthest buckets 128, 64, 32, and 16, and 8 from there on, and so does our node. Those four buckets cover fifteen sixteenths of the network, and knowing more nodes there shortens every lookup, as a measurement below shows.

**The table grows by splitting.** It starts as one bucket holding everyone. When that bucket is full, it splits: nodes that differ from us in the first bit stay in bucket 0, and nodes that match it move to a new bucket 1, which is now the last. Only the last bucket ever splits, since it is the one whose range contains our own ID. So the table's depth follows the size of the network: a node finds out how many nodes exist near it by how many times its last bucket fills.

**A node gets in only by answering.** A query from a stranger proves nothing, since anyone can send a packet that claims any ID. When a node we don't know asks us something, we answer it and then send it a `ping` of our own. Only its reply, carrying our transaction ID, puts it in the table.

**Old nodes stay.** A full bucket that can't split keeps the nodes it has, as long as they answer, and a newcomer waits in a short list beside the bucket. The Kademlia paper measured why: the longer a node has been online, the more likely it is to stay online. The rule has a second effect, which is that no one can push good nodes out of your table by arriving with many new ones. BEP 5 calls a node good when it has been heard from in the last 15 minutes, questionable after that, and bad once it has left queries unanswered. A waiting newcomer gets a bad node's place.

The arithmetic of the table is what makes a DHT possible. In a network of a million nodes, halving a million until fewer than 8 remain fills the first 17 buckets: 240 nodes in the four large ones, 8 in each of the next 13, and a few more in the buckets after. A table of around 360 nodes is enough to find any one of a million, and doubling the network adds one bucket of 8.

The table is [`routing_table.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/routing_table.py). libtorrent's is [`routing_table.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/routing_table.cpp), where the rules above are in `add_node_impl`.

#### The lookup

Everything the DHT does is one procedure: find the nodes closest to a target. Finding a torrent's peers is a lookup toward its info hash. Announcing is the same lookup, followed by a message to the nodes it found. Joining the network is a lookup toward your own ID.

Start one toward a random ID, on IPv4 alone to keep the output to one node's:

```
python3 dht.py nodes random --ipv4
```

<div class="breakout">

```
    0.0  IPv4 listening on UDP port 62978, ID fec6e7fad4f61715e940d39e426a0e70a665dc38, 0 nodes remembered, 4 bootstrap hosts
    0.1  IPv4 lookup started: bootstrap fec6e7fad4f61715e940d39e426a0e70a665dc38
    0.4  IPv4 lookup started: find node 32ce846c3cbd1bed81a5a82e550004cc4606ee32
    0.6  IPv4 step 0: e1a0d1d6 shares 0 bits with the target, named 8 nodes
    0.6  IPv4 step 0: f2009171 shares 0 bits with the target, named 8 nodes
    0.6  IPv4 step 0: e86c6fe3 shares 0 bits with the target, named 8 nodes
    0.6  IPv4 step 0: ed1f21a7 shares 0 bits with the target, named 8 nodes
    0.6  IPv4 step 1: 34bc7594 shares 5 bits with the target, named 8 nodes
    0.6  IPv4 step 0: c32bada8 shares 0 bits with the target, named 8 nodes
    0.6  IPv4 step 1: 362d37bc shares 5 bits with the target, named 0 nodes
    0.7  IPv4 step 2: 3271a7ea shares 8 bits with the target, named 8 nodes
    0.7  IPv4 step 1: 319b4d2d shares 6 bits with the target, named 8 nodes
    0.7  IPv4 step 1: 3353bdd9 shares 7 bits with the target, named 8 nodes
    0.7  IPv4 step 1: 30c75cf1 shares 6 bits with the target, named 8 nodes
    0.7  IPv4 step 3: 32d660a4 shares 11 bits with the target, named 8 nodes
    0.7  IPv4 step 3: 32ded4e9 shares 11 bits with the target, named 8 nodes
    0.7  IPv4 step 1: 32eeec34 shares 10 bits with the target, named 8 nodes
...
    1.0  IPv4 step 5: 32cea93f shares 18 bits with the target, named 8 nodes
    1.0  IPv4 step 6: 32ce8351 shares 21 bits with the target, named 8 nodes
    1.0  IPv4 step 6: 32ce8a18 shares 20 bits with the target, named 8 nodes
    1.0  IPv4 step 6: 32ce8fab shares 20 bits with the target, named 8 nodes
    1.0  IPv4 step 5: 32ce7dfd shares 16 bits with the target, named 8 nodes
    1.1  IPv4 step 5: 32ce9a3d shares 19 bits with the target, named 8 nodes
...
   16.6  IPv4 lookup finished: find node, asked 61 nodes, 16 never answered, 8 closest answered
IPv4: the closest nodes found to 32ce846c3cbd1bed81a5a82e550004cc4606ee32
  32ce87f0dceba7e60fa3de927240cdb9a43a339e shares  22 bits, at 198.51.100.2:45428
  32ce83515c66a30b78df5850a31cface8582744b shares  21 bits, at 198.51.100.3:6881
  32ce8fabd21f0a95434218d928ac996bb1c3f815 shares  20 bits, at 198.51.100.4:33182
  32ce8a18eb36606e761b368bf5e190937f03cf85 shares  20 bits, at 198.51.100.5:6889
  32ce9207f05264898ccc0418107c2c2104700c2d shares  19 bits, at 198.51.100.6:16723
  32ce9a3d2ce2f4eaf44425f934254dc89d3cef28 shares  19 bits, at 198.51.100.7:40812
  32cea93f9ebbee92010c2cadcaa537e1efb530bd shares  18 bits, at 198.51.100.8:6883
  32ceba958f807145f70edffa125d5aca46085450 shares  18 bits, at 198.51.100.8:6889
```

</div>

Each line is one answer arriving. Read down the column of shared bits. The lookup began by asking the nodes in our own table closest to the target, which is step 0. This node had only just started, and the few nodes it knew shared no leading bits with the target at all: they were in the wrong half of the network. Each answered with the 8 nodes in its own table closest to the target. Those nodes, asked at step 1, shared 5 to 10 bits with it, and named nodes that shared more still. Six steps took the lookup from the wrong half of the network to a node sharing 22 bits with the target, which among tens of millions of nodes is as close as any node is, and all of it happened between 0.6 and 1.1 seconds after the program started. Your node, starting from the nodes it remembered from the last exercise, begins closer and needs fewer steps, and its output has a few more lines at the top than ours.

It converges because of how every table is arranged. A node always knows its own surroundings far better than a distant node does. So whoever we ask, wherever they are, they can name nodes at least one bit closer to the target than they are themselves, and usually several bits. Every answer at least halves the remaining distance. Halving twenty times is enough to single out one node in a million, and with each answer naming 8 nodes and each bucket of the far table holding many, a real lookup needs far fewer steps than that.

Our node does all the asking. The nodes it asks answer from their own tables and do nothing more, which is why this is called an iterative lookup. The details, which are libtorrent's:

- **Five questions at once.** The lookup keeps one list of every node it has heard of, sorted by distance to the target, and keeps questions out to the 5 closest it hasn't asked. The Kademlia paper calls this number α and proposed 3.
- **Patience of one second.** A question unanswered after a second stops counting against the five, and the lookup asks another node in its place. The slow node's answer still counts if it comes within 15 seconds. A dead node costs the lookup a second, not fifteen.
- **The end.** The lookup is finished when the 8 closest nodes on its list have all answered, since then none of them knows of anyone closer.

That last rule explains the pause at the end of the output, from 1.1 seconds to 16.6. The lookup had its answer in the first second, but a node on its list closer than the eighth had not answered, and until that node's 15 seconds ran out, the lookup could not rule out that it was real. The count of nodes that never answered is on the last line. On the live network it was between a quarter and a half of the nodes asked in our runs, most likely because many nodes sit behind routers that drop packets from strangers, which a later section comes back to.

How slowly the number of steps grows is the central claim of Kademlia, and you can measure it. `simulate.py` builds whole DHTs inside one program: real nodes, the same code, with packets passed in memory and a clock that is only a number, so an hour takes seconds. It runs fifty lookups in each network and compares what they found with the true answer, which it can see and no node can.

```
python3 simulate.py
```

It takes a couple of minutes, and prints one line per network. Our results, with the 3,000-node network from a longer run:

<div class="breakout">

| Nodes | Buckets of 8: each node knows | steps | nodes asked | Larger far buckets: each node knows | steps | nodes asked |
|---|---|---|---|---|---|---|
| 100 | 36 | 1.2 | 13.9 | 71 | 0.6 | 11.9 |
| 300 | 47 | 1.4 | 16.4 | 252 | 0.4 | 10.0 |
| 1,000 | 56 | 2.1 | 22.0 | 263 | 1.1 | 13.6 |
| 3,000 | 61 | 2.5 | 25.8 | 275 | 1.4 | 16.7 |

</div>

A step is one answer leading to a closer node, so 2.5 steps means the closest nodes were found two or three answers past the nodes the lookup started with. Every lookup in every network found all 8 of the true closest nodes. The left half is the table BEP 5 describes, 8 nodes in every bucket: the network grew thirtyfold, each node's table less than doubled, and a lookup needed 1.3 more steps. The right half is the table the node really uses. It spends more memory on the far buckets and saves about a step on every lookup, which on the internet is a round trip to another continent.

The lookup is [`traversal_algorithm.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/traversal_algorithm.py), and its 100 lines are worth reading whole. libtorrent's is [`traversal_algorithm.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/traversal_algorithm.cpp), where `add_requests` is our `next`.

### Storing and finding peers

#### Finding a torrent's peers

Now the purpose of all of it. Ask the DHT who is sharing a torrent. This info hash is the Debian 13.8 network installer's:

```
python3 dht.py peers e75a1a6b922815d64cfa9b8904208d3a85143495
```

<div class="breakout">

```
    0.4  IPv4 lookup started: get peers e75a1a6b922815d64cfa9b8904208d3a85143495
    0.4  IPv6 lookup started: get peers e75a1a6b922815d64cfa9b8904208d3a85143495
    0.5  IPv6 step 0: 8c83260b shares 1 bit with the target, named 8 nodes
    0.6  IPv4 step 0: b1390ae4 shares 1 bit with the target, named 8 nodes
    0.6  IPv6 step 0: bfb6ed5e shares 1 bit with the target, named 8 nodes
    0.6  IPv6 step 0: bc221b02 shares 1 bit with the target, named 8 nodes
    0.6  IPv6 step 0: 8a419dcd shares 1 bit with the target, named 0 nodes
    0.6  IPv4 step 0: bb86ca09 shares 1 bit with the target, named 8 nodes
    0.6  IPv4 step 0: a4e22e83 shares 1 bit with the target, named 1 node
    0.6  IPv6 step 0: ad112e77 shares 1 bit with the target, named 8 nodes
...
    1.0  IPv4 step 3: e75a3cad shares 18 bits with the target, named 7 nodes and 100 peers
    1.0  IPv4 step 2: e75125bd shares 12 bits with the target, named 8 nodes and 3 peers
    1.0  IPv4 step 5: e75a50e4 shares 17 bits with the target, named 8 nodes and 79 peers
    1.0  IPv4 step 3: e758ac9c shares 14 bits with the target, named 8 nodes and 3 peers
    1.0  IPv4 step 4: e75ab601 shares 16 bits with the target, named 8 nodes and 29 peers
    1.0  IPv6 step 3: e75a2a38 shares 18 bits with the target, named 8 nodes and 25 peers
    1.1  IPv4 step 4: e75aa50f shares 16 bits with the target, named 8 nodes and 22 peers
    1.1  IPv4 step 4: e75a1e64 shares 21 bits with the target, named 8 nodes and 100 peers
...
   17.3  IPv6 lookup finished: get peers, asked 61 nodes, 26 never answered, 8 closest answered, 134 peers
   17.4  IPv4 lookup finished: get peers, asked 72 nodes, 24 never answered, 8 closest answered, 477 peers
IPv4: the closest nodes found to e75a1a6b922815d64cfa9b8904208d3a85143495
  e75a1a6b922815d64cfa9b8904208d6fa64cd727 shares 121 bits, at 198.51.100.9:10240
  e75a1a6b922815d64cfa9b8904208d61abef0513 shares 121 bits, at 198.51.100.10:10240
  e75a1a6b922815d64cfa9b8904208db515cdfe09 shares 120 bits, at 198.51.100.11:10240
  e75a1a6b922815d64cfa9b8904208d8ba5bbf187 shares 120 bits, at 198.51.100.12:10240
  e75a1e64fdabdd381d19ba34d7b8e18636cd4605 shares  21 bits, at 198.51.100.13:37187
  e75a1c7b5cae11fb158d7b11a4eed962bbac801e shares  21 bits, at 198.51.100.14:25443
  e75a3cad0b9a4410cb4f29137209e9d566e34e37 shares  18 bits, at 198.51.100.15:4847
  e75a2ef094772b5d3363656ae0303ef1cecab799 shares  18 bits, at 198.51.100.16:49152
IPv4: 477 peers
  198.51.100.17:6881
  198.51.100.18:42071
  198.51.100.18:48982
  ...
  and 467 more
IPv6: the closest nodes found to e75a1a6b922815d64cfa9b8904208d3a85143495
  e75a1c7b5cae11fb158d7b11a4eed962bbac801e shares  21 bits, at [2001:db8::1]:25443
  e75a2a38c8bf53a9d7acbebaa035b5311a34a7e2 shares  18 bits, at [2001:db8::2]:40295
  e75a5afe7db24d35f517ebf9da6582eeebe664ba shares  17 bits, at [2001:db8::3]:49367
  e75a6ab4e9238dc0d3d9acf0a50c4ae5d037d377 shares  17 bits, at [2001:db8::4]:11836
  e75a6f67e9240d350cee7d030ee9cceae503255b shares  17 bits, at [2001:db8::5]:52919
  e75a6da62697dd219be36b443768f9362e55f2bb shares  17 bits, at [2001:db8::6]:38469
  e75a66a919cfbe67d0181e7e72e61ec258dad926 shares  17 bits, at [2001:db8::7]:24758
  e75a80152ae9d3f41989a2336c8566c2e12853c5 shares  16 bits, at [2001:db8::8]:33690
IPv6: 134 peers
  [2001:db8::9]:13507
  [2001:db8::9]:56881
  [2001:db8::a]:59595
  ...
  and 124 more
```

</div>

This is the lookup you just watched, sent as `get_peers` where the last one sent `find_node`. A node answering `get_peers` names the 8 closest nodes it knows, as before, and if it holds peers for that info hash, it includes them. Far from the info hash, nodes answer with nodes alone. As the lookup closes in, answers begin to carry peers, a hundred at a time at most, and the lookup collects them. Each peer is an IP address and a port where a BitTorrent client is accepting connections for that torrent. A client would now connect to them and begin downloading, and this is all that happens when a magnet link with no tracker comes to life.

If your computer has both IPv4 and IPv6, two lookups ran side by side, as in our output, and found two different sets of peers: 477 on IPv4 and 134 on IPv6. A later section explains why they are separate.

The other half is announcing. A client sharing a torrent runs the same lookup, and when it ends, sends `announce_peer` to the 8 closest nodes it found. Each stores the sender's address and port under the info hash. The node stores nothing else: an info hash is 20 bytes, and the addresses under it are all the node knows about the torrent.

Stored peers expire. Our node, like libtorrent, forgets a peer 45 minutes after its last announce, so a client that is still sharing announces again every half hour or so, and one that has left simply stops. Nothing is ever deleted on request, and nothing needs to be. The whole table renews itself continuously, which is how it stays true while the network changes underneath it. If one of the 8 nodes leaves, the next announce goes to whichever node is now among the closest.

A node holds only the torrents whose info hashes fall near its own ID, so a node on a network of millions holds peers for a handful, if any. The store is [`dht_storage.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht_storage.py), and libtorrent's is [`dht_storage.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/dht_storage.cpp).

#### Tokens

One detail of announcing guards against a specific misuse. The return address on a UDP packet is whatever the sender writes there. Without a check, anyone could send `announce_peer` packets naming a victim's address as a peer for a popular torrent, and thousands of clients would try to connect to it.

So a node stores an announce only when it comes with a token, and it hands tokens out only in replies to `get_peers`. A token is a few bytes that the node computes from three things: the IP address the `get_peers` came from, the info hash, and a secret only the node knows.

```
token = first 4 bytes of SHA-1(asker's IP address + secret + info hash)
```

When an `announce_peer` arrives, the node computes the token again for the address the announce came from and compares. A sender who forged its address never received the reply that held the token, and can't compute one without the secret. The node remembers nothing about the tokens it has given out. Its secret changes every 5 minutes, and it honors tokens made with the current secret and the one before, so a token is good for 5 to 10 minutes. The token is proof that the sender can receive packets at the address it claims, and the node keeps that proof without storing anything for any sender.

The `Tokens` class in `dht_storage.py` is twenty lines. libtorrent's `generate_token` and `verify_token` are in [`node.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node.cpp).

#### A DHT of your own

So far your node has asked and other nodes have answered. A node answers, too, and the clearest way to watch it is to run a small DHT of your own, on your own computer, apart from the real one. It takes four terminal windows, each in the same folder.

In the first, start a node alone, with no bootstrap hosts, printing every message:

```
python3 dht.py --alone --port 7001 --messages
```

In the second and third, start two more that join through the first:

```
python3 dht.py --bootstrap 127.0.0.1:7001 --port 7002 --messages
python3 dht.py --bootstrap 127.0.0.1:7001 --port 7003
```

The first window shows the others arriving. A `<` marks a message coming in and a `>` one going out:

<div class="breakout">

```
    2.2  IPv4 < find_node from 127.0.0.1:7002 f9de452bdab484495481837789a91c64713b3ceb
    2.2  IPv4 > ping to 127.0.0.1:7002
    2.2  IPv4 < reply to ping from 127.0.0.1:7002 f9de452bdab484495481837789a91c64713b3ceb
```

</div>

Those three lines are the rule from the routing table section. The new node asked a question, which proved nothing. The first node pinged it back, and the reply to that ping put it in the table.

In the fourth window, announce a torrent. Any 40 characters of base 16 will do for an info hash, and any port:

<div class="breakout">

```
python3 dht.py announce 21688d35c69ca58c7c40833c0e4cb715c8651df5 9999 --bootstrap 127.0.0.1:7001
```

</div>

<div class="breakout">

```
    0.1  IPv4 lookup started: announce 21688d35c69ca58c7c40833c0e4cb715c8651df5
    0.2  IPv4 step 0: ec2f78f0 shares 0 bits with the target, named 1 node
    0.2  IPv4 step 0: 1676f065 shares 2 bits with the target, named 2 nodes
    0.2  IPv4 step 0: f9de452b shares 0 bits with the target, named 1 node
    0.2  IPv4 lookup finished: announce, asked 3 nodes, 0 never answered, 2 closest answered, 0 peers
IPv4: the closest nodes found to 21688d35c69ca58c7c40833c0e4cb715c8651df5
  ec2f78f073f68f9e7769942ad3322d53a2c2e3ec shares   0 bits, at 127.0.0.1:7003, announced to
  f9de452bdab484495481837789a91c64713b3ceb shares   0 bits, at 127.0.0.1:7002, announced to
```

</div>

And in the second window, the node on port 7002 shows the other side of it:

<div class="breakout">

```
    8.2  IPv4 < get_peers from 127.0.0.1:60659 8f913f9d4caac68fc01b098fa1543962b4d6f389
    8.2  IPv4 < announce_peer from 127.0.0.1:60659 8f913f9d4caac68fc01b098fa1543962b4d6f389
    8.2  IPv4 storing peer 127.0.0.1:9999 for 21688d35c69ca58c7c40833c0e4cb715c8651df5
```

</div>

The `get_peers` earned the announcer a token, the `announce_peer` presented it, and the node stored the peer. Now ask for it, as any other client would:

<div class="breakout">

```
python3 dht.py peers 21688d35c69ca58c7c40833c0e4cb715c8651df5 --bootstrap 127.0.0.1:7001
```

</div>

<div class="breakout">

```
    0.2  IPv4 step 0: ec2f78f0 shares 0 bits with the target, named 1 node and 1 peer
    0.2  IPv4 step 0: 1676f065 shares 2 bits with the target, named 2 nodes
    0.2  IPv4 step 0: f9de452b shares 0 bits with the target, named 1 node and 1 peer
IPv4: 1 peer
  127.0.0.1:9999
```

</div>

That is a complete DHT: three nodes, a peer announced by one program and found by another that had never heard of the first. Stop the node on port 7002 with ctrl+c and ask again, and the node on 7003 still answers. Wait 45 minutes without announcing, and the peer is gone.

Two things in this exercise are worth a note. The first node's ID is not among the nodes announced to, though it is the closest: the others know it as their bootstrap host, and a node asks its bootstrap hosts for introductions without ever counting them as part of the network, which spares the well-known hosts the work of storing peers. And the short-lived `announce` and `peers` commands never appeared in any node's table. A node that will be gone in seconds marks its queries read-only, with the key `ro` from BEP 43, which asks other nodes to answer it and not remember it. The node you start with plain `python3 dht.py` stays, and takes full part.

On the real network your node also receives questions, and with `--messages` you can watch them. In our runs every one came from a node ours had contacted first, which is what a home router allows: it lets a reply back in through the opening an outgoing packet made, and drops packets from strangers. A node on a connection that accepts packets from anyone receives far more, and after a while, announces to store. That difference is why this section used a DHT of your own.

### On the real network

#### Joining, staying, and leaving

A node that has just been installed knows nobody. It needs one address to begin, and the mainline DHT's answer is a few well-known hosts, the bootstrap hosts, whose history the first part told. Ours are in the list at the top of [`dht.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht.py): `dht.libtorrent.org`, `dht.transmissionbt.com`, `router.bt.ouinet.work`, and `dht.ftorrent.com`.

**Joining is a lookup for your own ID.** The node asks the bootstrap hosts for nodes near itself and follows the answers, exactly as in any lookup. On the way in, it meets nodes at every distance, which fill its buckets from far to near, and it ends among its own closest neighbors, the ones it most needs to know and who most need to know it. Every node it asks also learns of it, and may ping it and take it into a table of its own.

**The bootstrap hosts are for the first time only.** They serve the entire network's newcomers on volunteered servers. When `dht.py` stops, it saves its ID and the nodes in its table to a file beside it, `nodes.json`, and starts from them the next time, as every BitTorrent client does. Run `python3 dht.py` again and the first line reports how many nodes it remembered. Remembered nodes are only candidates to ask. They go back into the table the way any node gets in, by answering.

**Staying means upkeep.** Nodes leave without saying so, and the only sign is silence. Every 5 seconds our node picks the node in its table that it has gone longest without checking and sends it one query: a `ping` if that node's bucket is full, and otherwise a `find_node` for an ID in that bucket's range, which checks on the node and asks it for more nodes to fill the bucket at once. A node that answers stays good. A node that fails to answer once is no longer named to others, and after a second failure gives up its place to a waiting newcomer. This is libtorrent's method. BEP 5 describes an older one, refreshing any bucket that has been quiet for 15 minutes.

**Leaving takes nothing.** A node that stops simply stops answering. Its neighbors' upkeep notices within minutes, the peers it stored are announced again within the half hour to the nodes that are closest now, and the peers it had announced expire. No message says goodbye, and nothing depends on one. A system built so that leaving requires no cooperation is one that survives every way a computer can leave, including the plug being pulled.

All of this is in [`node.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node.py): `bootstrap`, `refresh`, and `tick`, which runs a few times a second and starts everything the node does on its own initiative. libtorrent's are in [`node.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node.cpp) and [`refresh.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/refresh.cpp).

#### When nodes misreport

The DHT is open to anyone, and a node's ID is whatever the node says it is. Look again at the closest nodes in the Debian lookup above. On IPv4, the first four share 120 and 121 bits with the info hash. Among honest nodes with random IDs that can't happen: 2<sup>25</sup> is 33 million, so in a network of tens of millions, the closest node to anything shares about 25 bits with it. Those nodes chose their IDs. A node placed beside a torrent's info hash receives the questions and announces for that torrent, and some nodes go further and answer every question with an ID invented to sit beside whatever was asked. The history above tells who does this and why, from researchers to the indexers that build search engines from what they hear.

The network's defense is BEP 42, and the `ip` key from the ping section is its other half. A node's ID must begin with 21 bits computed from its own IP address, by a checksum of the address and a random number from 0 to 7. A node can't see its public address from behind a router, so it listens to what other nodes report in `ip`, and when several agree, takes an ID that fits. You watched your node do this in its first second:

<div class="breakout">

```
    0.4  IPv4 other nodes see us at 203.0.113.50
    0.4  IPv4 our ID is now 2df4a9e55d0b42f8a6c1907e2b34d58f6a1e0c05, made from that address
```

</div>

An ID that fits an address can't also be chosen to sit beside a target, so anyone can check a node's ID against the address its packets come from. Nothing forces nodes to comply, and old software doesn't. In our tables on the live network, between 73% and 79% of nodes had IDs that fit. So the rule is applied where it protects the most. Our node, like libtorrent, lets a node whose ID doesn't fit fill an open place in a bucket, and refuses to let it make the table deeper: only a node whose ID fits its address may cause a split, and only in a bucket where two thirds of the nodes fit too. Before we added the rule, a node of ours on the live IPv4 network split its table 123 buckets deep around invented IDs. With it, 21 to 25, which is the real depth of a network that size.

The other defenses are as plain:

- **One place per computer.** An IP address gets one place in the whole routing table, and a block of neighboring addresses one place per bucket, so one machine answering from a thousand ports can't fill a table with itself.
- **A limit per sender.** An address that sends more than 5 packets a second, averaged over 10 seconds, is ignored for 5 minutes, in [`dos_blocker.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dos_blocker.py).
- **Nothing believed unproven.** A reply counts only with a transaction ID we issued. A node enters the table only by answering. An announce is stored only with a token. A stored peer's IP address is always the one its packet came from, never one the message claims.

These rules protect a node's own table and store. They don't remove chosen IDs from a lookup's results, and libtorrent's don't either: the nodes closest to a popular info hash are whoever placed themselves there. A lookup still succeeds, because those nodes answer, and because eight nodes hold each list. In our runs between two nodes of ours on the live network, one announcing a made-up info hash and the other looking for it a minute later, 16 of 18 found it.

The checks are `secure_id` and `verify_id` in `node_id.py`, and `may_split`, `taken`, and `crowded` in `routing_table.py`. libtorrent's are in `node_id.cpp`, `routing_table.cpp`, and [`dos_blocker.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/dos_blocker.cpp).

#### IPv6

There are two mainline DHTs. BEP 32 added IPv6 in 2009 as a second network beside the first, not as a new kind of address in the old one: a node's IPv6 routing table holds only IPv6 nodes, its lookups ask only them, and the peers it finds are IPv6 peers. The message formats are the same, with 18-byte addresses where IPv4's are 6, under the key `nodes6` where IPv4 uses `nodes`.

On a computer with both families, `dht.py` opens two sockets and runs two nodes, each with its own ID, table, and store, which is why the `peers` command printed two sets of results. One node, `e75a1c7b`, is in both of our lists at the same port: a client that uses one ID in both networks. The two are joined in one place. A query can carry a `want` key asking for nodes of either family or both, so a node asked over IPv4 can answer with IPv6 nodes from its other table, and a client that has only IPv4 nodes to start from can still find its way into the IPv6 network. The IPv6 DHT is the smaller of the two, and in our runs it was also the plainer: no IDs beside the Debian info hash, and tables 19 and 21 buckets deep before we added the rule about splitting. Add `--ipv4` or `--ipv6` to any command to run one family alone.

#### From this node to libtorrent

You have now seen every part of the protocol at work. libtorrent's DHT is the same protocol, and its files map onto ours. The left column is our node, in ftorrent's repository. The middle column is libtorrent's, in the `src/kademlia` folder of [github.com/arvidn/libtorrent](https://github.com/arvidn/libtorrent/tree/v2.1.1/src/kademlia), which is `libtorrent/src/kademlia` on your disk if you cloned it at the start. Every name opens the file on GitHub.

| Our node | libtorrent 2.1.1 | What it does |
|---|---|---|
| [`node_id.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node_id.py) | [`node_id.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node_id.cpp) | IDs, distance, BEP 42 |
| [`msg.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/msg.py) | [`msg.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/msg.cpp) | checking a message's fields |
| [`rpc_manager.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/rpc_manager.py) | [`rpc_manager.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/rpc_manager.cpp) | open questions and timeouts |
| [`routing_table.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/routing_table.py) | [`routing_table.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/routing_table.cpp) | the table |
| [`traversal_algorithm.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/traversal_algorithm.py) | [`traversal_algorithm.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/traversal_algorithm.cpp), [`find_data.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/find_data.cpp), [`get_peers.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/get_peers.cpp), [`refresh.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/refresh.cpp) | the lookup and its kinds |
| [`dht_storage.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht_storage.py) | [`dht_storage.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/dht_storage.cpp) | stored peers |
| [`dos_blocker.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dos_blocker.py) | [`dos_blocker.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/dos_blocker.cpp) | the limit per sender |
| [`node.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/node.py) | [`node.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node.cpp) | the node, answering and asking |
| [`dht.py`](https://github.com/zootella/ftorrent/blob/master/docs/research/dht/dht.py) | [`dht_tracker.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/dht_tracker.cpp) | sockets and timers |

Start with [`node.cpp`](https://github.com/arvidn/libtorrent/blob/v2.1.1/src/kademlia/node.cpp). Its `incoming_request` is our `on_query`, one branch per query, and `routing_table.cpp`'s `add_node_impl` is our `replied`. Both are long, because they do the same job with a decade of production experience written into them.

What libtorrent does that our node leaves out, none of which changes the protocol you have learned:

- It allows one node per network within a single lookup, as well as within the table.
- When its store for one torrent is full, it stops handing out tokens for that torrent, so announces spill over to the next closest nodes.
- It caps the bytes per second it sends in replies.
- A full bucket replaces a slow node with a faster one, measured by round-trip time, and spreads its nodes evenly across the bucket's range.
- It joins and refreshes with `get_peers` where ours sends `find_node`, and marks its questions to bootstrap hosts with a key of its own, `bs`.

And it speaks the later extensions, which add features to a DHT that already works: BEP 33, counting a torrent's seeds and peers; BEP 44, storing small signed values of any kind, which is what Pkarr builds on; BEP 45, a node on several addresses at once; and BEP 51, the infohash sampling the history above describes.

The numbers have moved since 2002. The paper's buckets of 20 became mainline's 8, and then 128 where it helps. Its three questions at a time became five, its hourly refresh a check every 5 seconds, its 24-hour expiry 45 minutes. The design under the numbers has not moved at all. One measure of distance tells every node which few of its millions of peers are responsible for any key. A table of a few hundred nodes, kept by a rule about shared prefixes, is enough to find them in a few steps. And everything a node is told must be proven or renewed, so that no node has to be trusted and none has to stay. That is the whole of it, and it has been running, with no one in charge, since 2005.

## References

1. Maymounkov, P., and Mazières, D. *Kademlia: A Peer-to-peer Information System Based on the XOR Metric.* IPTPS 2002, LNCS 2429, pp. 53–65. https://pdos.csail.mit.edu/~petar/papers/maymounkov-kademlia-lncs.pdf ; workshop version https://www.scs.stanford.edu/~dm/home/papers/kpos.pdf
2. Kademlia project page, NYU, 2002–2003, archived copy. https://web.archive.org/web/20020604232531id_/http://kademlia.scs.cs.nyu.edu:80/
3. Clayton, R. *Workshop Report for IPTPS'02.* 2002. https://www.cl.cam.ac.uk/~rnc1/IPTPS02Report.pdf
4. Stoica, I., Morris, R., Karger, D., Kaashoek, M. F., and Balakrishnan, H. *Chord: A Scalable Peer-to-peer Lookup Service for Internet Applications.* SIGCOMM 2001. https://doi.org/10.1145/383059.383071
5. Litwin, W., Neimat, M.-A., and Schneider, D. A. *LH\*: Linear Hashing for Distributed Files.* ACM SIGMOD 1993, pp. 327–336. https://doi.org/10.1145/170035.170084
6. Karger, D., Lehman, E., Leighton, T., Panigrahy, R., Levine, M., and Lewin, D. *Consistent Hashing and Random Trees: Distributed Caching Protocols for Relieving Hot Spots on the World Wide Web.* STOC 1997. https://doi.org/10.1145/258533.258660
7. Plaxton, C. G., Rajaraman, R., and Richa, A. W. *Accessing Nearby Copies of Replicated Objects in a Distributed Environment.* SPAA 1997. https://doi.org/10.1145/258492.258523
8. Gribble, S. D., Brewer, E. A., Hellerstein, J. M., and Culler, D. *Scalable, Distributed Data Structures for Internet Service Construction.* OSDI 2000, pp. 319–332. https://www.usenix.org/legacy/events/osdi00/full_papers/gribble/gribble_html/
9. Ratnasamy, S., Francis, P., Handley, M., Karp, R., and Shenker, S. *A Scalable Content-Addressable Network.* SIGCOMM 2001. https://doi.org/10.1145/383059.383072
10. Rowstron, A., and Druschel, P. *Pastry: Scalable, Decentralized Object Location and Routing for Large-Scale Peer-to-Peer Systems.* Middleware 2001. https://doi.org/10.1007/3-540-45518-3_18
11. Zhao, B. Y., Kubiatowicz, J., and Joseph, A. D. *Tapestry: An Infrastructure for Fault-tolerant Wide-area Location and Routing.* UC Berkeley Technical Report UCB/CSD-01-1141, April 2001. https://www2.eecs.berkeley.edu/Pubs/TechRpts/2001/CSD-01-1141.pdf
12. Douceur, J. R. *The Sybil Attack.* IPTPS 2002. https://www.microsoft.com/en-us/research/wp-content/uploads/2002/01/IPTPS2002.pdf
13. Maymounkov, P. *Kademlia—my biggest contribution by far.* 2013 March 17, archived copy. https://web.archive.org/web/20130322031029id_/http://www.maymounkov.org:80/kademlia
14. McCaleb, J. Interview with Ratiatum, 2002 May 3, archived copy. https://web.archive.org/web/20030224034403id_/http://www.ratiatum.com:80/dossier.php?dossier=3&page=2
15. eDonkey2000. *News archive,* 2002–2004, archived copy. https://web.archive.org/web/20060821140907id_/http://www.edonkey2000.com:80/archive.html
16. IPTPS '03. *Program.* Berkeley, 2003 February 20–21. http://iptps03.cs.berkeley.edu/program.html
17. Freedman, M. J., and Mazières, D. *Sloppy hashing and self-organizing clusters.* IPTPS '03. https://www.cs.princeton.edu/~mfreed/docs/coral-iptps03.pdf
18. Bhagwan, R., Savage, S., and Voelker, G. M. *Understanding Availability.* IPTPS '03. https://cseweb.ucsd.edu/~voelker/pubs/avail-iptps03.pdf
19. Yagan, S. Written testimony, Senate Judiciary Committee hearing *Protecting Copyright and Innovation in a Post-Grokster World,* 2005 September 28. https://www.judiciary.senate.gov/imo/media/doc/yagan_testimony_09_28_05.pdf
20. Holz, T., Steiner, M., Dahl, F., Biersack, E., and Freiling, F. *Measurements and Mitigation of Peer-to-Peer-based Botnets: A Case Study on Storm Worm.* USENIX LEET 2008. https://www.usenix.org/legacy/event/leet08/tech/full_papers/holz/holz_html/
21. eMule project. *News,* 2003–2008. https://www.emule-project.com/home/perl/news.cgi?l=1
22. Stutzbach, D., and Rejaie, R. *Improving Lookup Performance over a Widely-Deployed DHT.* IEEE INFOCOM 2006. https://www.cs.uoregon.edu/Reports/TR-2005-005.pdf
23. Steiner, M., En-Najjary, T., and Biersack, E. W. *A Global View of KAD.* ACM IMC 2007. https://doi.org/10.1145/1298306.1298323
24. Jones, B. *BitTorrent's DHT Turns 10 Years Old.* TorrentFreak, 2015 June 7. https://torrentfreak.com/bittorrents-dht-turns-10-years-old-150607/
25. Loewenstern, A., and Swartz, A. *Khashmir.* SourceForge, 2002–2003; CVS history at https://github.com/wiedi/khashmir
26. Azureus. *What's new in 2.3.0.0.* 2005 May, archived copy. https://web.archive.org/web/20050503161220id_/http://azureus.sourceforge.net/whatsnew2300.php
27. BitTorrent, Inc. *BitTorrent Goes Trackerless.* 2005 May, archived copy. https://web.archive.org/web/20050520004625id_/http://www.bittorrent.com:80/trackerless.html
28. Loewenstern, A., and Norberg, A. *DHT Protocol.* BEP 5. https://www.bittorrent.org/beps/bep_0005.html
29. LimeWire wiki. *Mojito.* Archived 2008. https://web.archive.org/web/20080305074633id_/http://wiki.limewire.org:80/index.php?title=Mojito
30. Wolchok, S., Hofmann, O. S., Heninger, N., Felten, E. W., Halderman, J. A., Rossbach, C. J., Waters, B., and Witchel, E. *Defeating Vanish with Low-Cost Sybil Attacks Against Large DHTs.* NDSS 2010.
31. Wang, L., and Kangasharju, J. *Real-World Sybil Attacks in BitTorrent Mainline DHT.* IEEE Globecom 2012; and *Measuring Large-Scale Distributed Systems: Case of BitTorrent Mainline DHT.* IEEE P2P 2013. https://www.cs.helsinki.fi/u/lxwang/publications/P2P2013_13.pdf
32. Norberg, A. *DHT Security extension.* BEP 42. https://www.bittorrent.org/beps/bep_0042.html
33. Norberg, A. *DHT Bootstrap Update.* BitTorrent Engineering Blog, 2013 December 19. https://engineering.bittorrent.com/2013/12/19/dht-bootstrap-update/
34. Norberg, A. *DHT bootstrap node.* libtorrent blog, 2016 September 4. https://blog.libtorrent.org/2016/09/dht-bootstrap-node/
35. bittorrent.org. *Index of BEPs,* including BEPs 32, 33, 43, 44, 45, 46, and 51. https://www.bittorrent.org/beps/bep_0000.html
36. Crosby, S. A., and Wallach, D. S. *An Analysis of BitTorrent's Two Kademlia-Based DHTs.* Rice University TR07-04, 2007.
37. Trautwein, D., et al. *Design and Evaluation of IPFS.* SIGCOMM 2022. https://arxiv.org/abs/2208.05877
38. Lange, F. *discv5 rationale.* Ethereum devp2p, 2019. https://github.com/ethereum/devp2p/blob/master/discv5/discv5-rationale.md
39. DeCandia, G., Hastorun, D., Jampani, M., Kakulapati, G., Lakshman, A., Pilchin, A., Sivasubramanian, S., Vosshall, P., and Vogels, W. *Dynamo: Amazon's Highly Available Key-value Store.* SOSP 2007. https://www.allthingsdistributed.com/files/amazon-dynamo-sosp2007.pdf
40. Lakshman, A., and Malik, P. *Cassandra: A Decentralized Structured Storage System.* LADIS 2009. https://www.cs.cornell.edu/projects/ladis2009/papers/lakshman-ladis2009.pdf
41. Baumgart, I., and Mies, S. *S/Kademlia: A Practicable Approach Towards Secure Key-Based Routing.* ICPADS 2007. https://telematics.tm.kit.edu/publications/Files/267/SKademlia_2007.pdf
42. Wolchok, S., and Halderman, J. A. *Crawling BitTorrent DHTs for Fun and Profit.* USENIX WOOT 2010. https://www.usenix.org/legacy/event/woot10/tech/full_papers/Wolchok.pdf
43. The 8472. *DHT Infohash Indexing.* BEP 51. https://www.bittorrent.org/beps/bep_0051.html
44. Seidenberger, Pursell, and Maiti. *MagnetDB.* ICWSM 2025. https://arxiv.org/abs/2501.09275
