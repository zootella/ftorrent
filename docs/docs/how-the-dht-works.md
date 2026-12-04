---
title: How the Mainline DHT Works
description: The history of BitTorrent's mainline DHT, from a 2002 workshop paper filed under "Miscellaneous" through the file-sharing networks that put it to work within months, to the tens of millions of computers running it today. Then how it works, at the level of the real code.
---

# How the Mainline DHT Works

> Prepared by [Claude Code](https://claude.ai/code) using Opus 5.5
> <br>Published: 2026 December 3
> <br>Revised: 2026 December 3
> <br>Cite as: ftorrent. *How the Mainline DHT Works.* December 2026. https://docs.ftorrent.com/how-the-dht-works.html
> <br>Keywords: Kademlia, distributed hash table, mainline DHT, BEP 5, Overnet, eMule Kad, Khashmir, history of peer-to-peer

Every BitTorrent client in common use runs a small piece of a database that has no server. It holds, for any torrent, a list of the computers sharing it, spread across the computers themselves, and any client can find any entry in a handful of steps by asking strangers who are each a little closer to the answer. This is the mainline DHT, the distributed hash table that lets a magnet link work with no tracker at all, and it is built on Kademlia, a design two researchers at New York University described in a workshop paper in 2002.

This article has two parts. The first is the history: the problem, the paper, the file-sharing programmers who put it to work before the paper was even in print, the two incompatible DHTs BitTorrent launched fifteen days apart in 2005, and the decade of hardening that followed. The second part explains how the mainline DHT works, at the level of the code that runs it.

## The history of the mainline DHT

A peer-to-peer network still needs a place for its peers to meet, and a server is one place, which is one computer to overload and one to switch off. Kademlia's story is how that place was spread across the peers themselves: first as a proof in an academic paper, then within months in file-sharing programs written by people who needed it immediately and changed it as they went, and finally in a protocol tens of millions of computers run today.

### A server at its limit

In May 2002, Jed McCaleb was running eDonkey2000, a file-sharing network he had written for his company, MetaMachine. Its users found each other through servers anyone could run, and the public ones had become a single crowd:

> So basically the problem now is that a server that joins the group of public servers gets more or less hammered by all the users out there. This obviously can't scale forever and is pretty much at its limit now.
>
> *[Jed McCaleb](https://en.wikipedia.org/wiki/Jed_McCaleb), [interview with Ratiatum](https://web.archive.org/web/20030224034403id_/http://www.ratiatum.com:80/dossier.php?dossier=3&page=2), 2002 May 3*

"For the past month or two," he said, "I've been working on a new decentralized network." It would be built on an idea from a paper that had just gone to a workshop at MIT.

### The DHT wave of 2001

Computer scientists had spent 2001 on the same problem from the other end. A distributed hash table assigns every key and every computer a number in the same space, and makes each computer responsible for the keys whose numbers are close to its own, so that a lookup becomes a walk toward a number. Four designs appeared that year: [Tapestry](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2001/CSD-01-1141.pdf) from Berkeley in April, [Chord](https://doi.org/10.1145/383059.383071) from MIT and [CAN](https://doi.org/10.1145/383059.383072) from Berkeley at SIGCOMM in August, and [Pastry](https://doi.org/10.1007/3-540-45518-3_18) from Microsoft Research and Rice in November. Underneath them were two papers from 1997, Plaxton, Rajaraman, and Richa's prefix routing and Karger and colleagues' consistent hashing.

The field met for the first time as a field at the [International Workshop on Peer-to-Peer Systems](https://web.archive.org/web/20011115021530id_/http://www.cs.rice.edu:80/Conferences/IPTPS02/), IPTPS, at the MIT Faculty Club in Cambridge, Massachusetts, on 2002 March 7 and 8. Its organizers had planned to invite 35 people for a day and a half; 99 papers were submitted, and they scaled up to 50 authors and 32 position papers, 26 of them presented.

### The paper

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

### The author ships it first

The application the revised paper mentioned already existed. On 2002 February 20, sixteen days after the acceptance, the project's page at NYU announced:

> The first real-life application of KADEMLIA is the content sharing software VARVAR. VARVAR currently consists of a Java implementation of a superset of KADEMLIA, and a distributed downloading algorithm by Jed McCaleb, which algorithm is also the core of http://www.EDonkey2000.com's file sharing client.
>
> *[Kademlia project page](https://web.archive.org/web/20020604232531id_/http://kademlia.scs.cs.nyu.edu:80/), NYU, 2002 February 20*

Maymounkov released VARVAR 0.1.0 on 2002 May 20, "Basic, first beta release. Contains bare bones implementation of Kademlia and a complete implementation of EDonkey2000's Multi-Source Transfer Algorithm." It ran in a browser at `localhost:8888`, its download page listed its platforms as "Windows 98/NT/2000/XP/ME/PhD," and its forum had 202 registered users by August, with sections in English, German, French, Polish, Bulgarian, and Spanish. Its home page imagined more than file sharing, a "PEER WEB" of "common users who can not only retrieve information (e.g. browse web-sites) but also publish rich content of their own." VARVAR was small and short-lived, but the Java implementation of Kademlia it was built on, copyright Petar Maymounkov 2002, is credited in the source of eMule's Kademlia network to this day.

### Overnet

eDonkey's site announced the new network, Overnet, on 2002 June 18, and opened its public beta on July 19:

> So at long last I think Overnet is ready to be tested by many people. Overnet is the new serverless version of the donkey. It uses the same download mechanism but you no longer have to try and connect to a server.
>
> *eDonkey2000 news, ["Overnet public beta"](https://web.archive.org/web/20060821140907id_/http://www.edonkey2000.com:80/archive.html), 2002 July 19*

Overnet's About page thanked Petar Maymounkov first among its acknowledgments. Its own pages never used the word Kademlia, only "distributed hashtable," and it changed the design to fit eDonkey: 128-bit identifiers, from the MD4 hash family eDonkey already used, with UDP for searching and publishing and eDonkey's multi-source download underneath. By December eDonkey's news page was urging its users to switch, and in January 2003 the eDonkey client became a hybrid of both networks, "the product of a donkey and some sort of jellyfish," in the announcement's words. On the same day Overnet's beta opened, 2002 July 19, a Python library "of the Kademlia flavor" called Khashmir was registered on SourceForge. It would become BitTorrent's DHT.

### Berkeley, February 2003

The second IPTPS met at the Claremont Hotel in Berkeley on 2003 February 20 and 21, with Mazières on its program committee, and the field's research and its first deployment were on the same program. Freedman and Mazières presented Coral, a design built on what they called a "distributed sloppy hash table," and asked a question in its introduction:

> For example, can DHTs be used to implement file-sharing, by far the most popular peer-to-peer application?
>
> *Michael J. Freedman and David Mazières, ["Sloppy hashing and self-organizing clusters"](https://www.cs.princeton.edu/~mfreed/docs/coral-iptps03.pdf), IPTPS '03*

The next paragraph opened, "Thus far, the answer to these questions is no." On Friday morning, in a session of invited talks, Jed McCaleb gave ["Overnet: a Real World Peer to Peer application."](https://web.archive.org/web/20030401225107/http://iptps03.cs.berkeley.edu:80/program.html) At the same workshop, Ranjita Bhagwan, Stefan Savage, and Geoffrey Voelker presented a measurement of Overnet itself, which saw 70,000 to 90,000 distinct hosts a day, with two observations: "To our knowledge, Overnet is the only widely deployed DHT-based peer-to-peer network," and, because it was closed source, "to perform our availability measurements we had to reverse engineer various aspects of the Overnet protocol." Mazières recalled the invitation eighteen years later: "I'd invited him to give a keynote at a workshop on peer-to-peer systems many years before."

Overnet's end came from outside the code. In September 2005, MetaMachine's president [told a Senate committee](https://www.judiciary.senate.gov/imo/media/doc/yagan_testimony_09_28_05.pdf) that the company could not afford to fight the record industry in court and would convert its users to a licensed service. A year later, both sites were replaced with [a notice](https://web.archive.org/web/20061004012538id_/http://edonkey2000.com:80/): "The eDonkey2000 Network is no longer available." The network, which needed no one's permission to run, kept running. Researchers counted 45,000 to 80,000 Overnet peers online at once from October 2007 to February 2008, many of them computers infected by the Storm Worm, whose botnet had adopted the Overnet protocol to pass its commands.

### eMule's Kad

eMule, an open-source client for the eDonkey network, built its own Kademlia instead of joining Overnet. A developer named Barry Dunne began in 2003 with a client meant to be compatible with Overnet, and the developer who finished it, who signs as Unknown1, explained why the team changed course:

> I studied the Overnet network very hard and created a Overnet compatable eMule client. (Minus lowID support).. After looking at it very hard, I saw some issues with the Overnet protocol that I didn't like. With the network not being ours, I also wouldn't be able to change it without breaking Overnet protocol.. So, we as a team decided to do our own protocol with a modified form of Kademlia..
>
> For those that understand Kademlia, the concept looks just fine on paper. (Check Kademlia Documentation for technical interests)
> But in a pratical enviroment, the paper doesn't hold very well..
>
> *Unknown1, ["eMule v.40f is available"](https://web.archive.org/web/20031225025359id_/http://www.emule-project.net:80/home/perl/news.cgi?l=1&cat_id=&b=0), eMule project news, 2003*

Every source file of eMule's Kad carries Dunne's 2003 copyright above a second notice: "This work is based on the java implementation of the Kademlia protocol," credited to Maymounkov, 2002. eMule 0.42 opened Kad to everyone on 2004 February 27, and it became the largest Kademlia network of its decade: 980,000 peers online at once in June 2005, by Daniel Stutzbach and Reza Rejaie's measurement, and 3 to 4.3 million distinct peers in each full crawl by Moritz Steiner, Taoufik En-Najjary, and Ernst Biersack in 2006. Because it was open source, it became the field's laboratory, "the first widely deployed open-source peer-to-peer system relying on a DHT," in Steiner's words, and the research changed the code: in 2008 eMule limited how many contacts from one /24 network could enter a routing table, "supposed to make routing attacks against kad more difficult / resource-intensive," and in 2009 it credited a lookup fix to researchers at the University of Minnesota. eMule's community releases and aMule still ship Kad in 2026.

### BitTorrent's two DHTs, fifteen days apart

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

### Clients join the mainline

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

### Gnutella's Kademlia

LimeWire, a Gnutella client, added a Kademlia of its own around 2007, called Mojito:

> Mojito is the name of LimeWire's Kademlia implementation. The Mojito DHT is a general purpose DHT and not specific to the Gnutella Network or the LimeWire client.
>
> *LimeWire wiki, ["Mojito"](https://web.archive.org/web/20080305074633id_/http://wiki.limewire.org:80/index.php?title=Mojito), captured 2008 March 5*

LimeWire used it to find more sources for a file and to reach computers behind firewalls. Its design notes are candid about the gap between paper and practice: Kademlia "is however a bit tricky and non-trivial to implement because there are many little details that are not written down and, or people haven't even thought about." Mojito's oldest code lives in the package `de.kapsi.net.kademlia`, the namespace of [Roger Kapsi](https://github.com/rkapsi), who later wrote the Ardverk DHT. Unlike eMule's Kad, which users could switch off, LimeWire's DHT participation was controlled by a setting the company could change remotely. In 2009 [Raphael Manfredi](https://github.com/rmanfredi)'s gtk-gnutella implemented a DHT compatible with Mojito and joined the same network, moving its searches for files by hash off Gnutella's flooding, as its [changelog](https://github.com/gtk-gnutella/gtk-gnutella/blob/devel/ChangeLog) put it: "They are now performed through the DHT, which has the suitable topology to do so efficiently." It turned the DHT on by default in March 2010 and runs it still.

### Hardening, 2009 to 2016

The DHTs were open to anyone, and the research of the late 2000s showed what that meant. In 2009 a University of Washington team built Vanish, which made messages self-destruct by scattering key shares across the Vuze DHT, as Azureus was then called; within months, a team from Michigan, Princeton, and Texas showed it could recover keys for more than 99% of Vanish messages by running many fake nodes, at a cost of $5,900 a year against Vanish's estimate of $860,000. In 2012, Liang Wang and Jussi Kangasharju of the University of Helsinki counted around 300,000 such nodes in the mainline DHT itself.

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

### Indexing the DHT

Anyone can join the DHT, and every node hears the questions that pass through it. An info hash in a `get_peers` query is a torrent someone wants, and the metadata extension that makes magnet links work will fetch that torrent's name and file list from the swarm. Put together, those two facts are enough to build a search engine with nothing behind it but the DHT.

Researchers showed it first. In 2010 Scott Wolchok and J. Alex Halderman of the University of Michigan [crawled the Vuze DHT](https://www.usenix.org/legacy/event/woot10/tech/full_papers/Wolchok.pdf) and built an index of "over one million torrents in under two hours using a single desktop PC." Over 16 days the same crawl recorded "7.9 million IP addresses downloading 1.5 million torrents," and they concluded that tracking through the DHT "will not help users hide their activities." The DHT answers "who else has this?" for anyone who asks, including someone who is only listening.

Public indexes followed, and since 2017 anyone can run one: [magnetico](https://github.com/boramalper/magnetico), by Bora M. Alper, describes itself as an "Autonomous (self-hosted) BitTorrent DHT search engine suite," and [bitmagnet](https://github.com/bitmagnet-io/bitmagnet) is a current one. Researchers use the same method to study what the DHT carries: [MagnetDB](https://arxiv.org/abs/2501.09275), published in 2025, catalogued 28,606,694 torrents discovered through the DHT between December 2018 and September 2024.

The early method was costly for everyone else on the network, and The 8472 wrote BEP 51 to replace it:

> DHT indexing already is possible and done in practice by passively observing ``get_peers`` queries. But that approach is inefficient, favoring indexers with lots of unique IP addresses at their disposal. It also incentivizes bad behavior such as spoofing node IDs and attempting to pollute other nodes' routing tables.
>
> *The 8472, [BEP 51: DHT Infohash Indexing](https://www.bittorrent.org/beps/bep_0051.html), 2016*

A passive indexer runs as many nodes as it can, with IDs spread across the whole space, so that as many questions as possible pass through it: the same fake-node pattern BEP 42 was written against. BEP 51 lets an indexer ask instead. A new query, `sample_infohashes`, returns a random sample of the info hashes a node is storing, how many it holds in all, and an interval of up to six hours before the node will give a new sample. With it, "a single node should be able to survey the entire DHT within a few hours without having to resort to non-compliant behavior." Ordinary clients only answer the query. The BEP expects "a few specialized indexers in the network use it as building block to create and curate a database of available torrents and then make it available to endusers through other means, e.g. as a web service or through torrent feeds." libtorrent has answered it since 2017.

### Finding the first node

A DHT client starting for the first time knows no one, so it needs a first address. BitTorrent 4.1.0's torrent maker filled in `router.bittorrent.com:6881`, and the specification asked creators not to make that a habit: "Please do not automatically add "router.bittorrent.com" to torrent files or automatically add this node to clients routing tables." For years that host simply ran an ordinary DHT node, which Norberg described in 2013 when BitTorrent, Inc. rewrote and open-sourced it:

> Since the default routing table size is 8 nodes per bucket, half of all requests to the bootstrap would get the same 8 nodes handed back to it. At several thousand requests per second, this would effectively DDoS any poor node that happened to end up in its routing table.
>
> *Arvid Norberg, ["DHT Bootstrap Update"](https://engineering.bittorrent.com/2013/12/19/dht-bootstrap-update/), BitTorrent Engineering Blog, 2013 December 19*

Chroboczek added Transmission's bootstrap host in 2009 with a comment that states the ethic: "We really don't want to abuse our bootstrap nodes. Be glacially slow." He also wrote `dht-bootstrap`, a node that keeps only a window of recently reachable nodes, from an idea of Greg Hazel's. libtorrent got its own default node, `dht.libtorrent.org:25401`, in 2016, which Norberg tuned to run "on a low-end machine." Volunteers fill gaps: Steven Siloti started a node for the IPv6 DHT "years ago," and asked in 2024 that qBittorrent not add it, since "It's on a tiny VPS so it probably can't handle the amount of traffic qBittorrent would send." Others today include eQualitie's `router.bt.ouinet.work` and ftorrent's own [`dht.ftorrent.com`](https://github.com/zootella/ftorrent/blob/master/open/dht/README.md). BitTorrent's original routers, `router.bittorrent.com` and `router.utorrent.com`, still resolve in DNS but did not answer DHT queries in October 2026.

### How big

Every count of the mainline DHT is an estimate, made by crawling part of it and inferring the rest. Scott Crosby and Dan Wallach found a million live nodes in each of BitTorrent's two DHTs in 2007. Raul Jimenez and colleagues at KTH found over 3 million in 2009 and cited estimates up to 9.5 million in 2011. Wang and Kangasharju, crawling for two and a half years, argued that earlier crawlers built on libtorrent had seen only a quarter to a third of the network, and reported in 2013:

> MLDHT is the largest P2P system today with 15–27 million concurrent users online.
>
> *Liang Wang and Jussi Kangasharju, ["Measuring Large-Scale Distributed Systems: Case of BitTorrent Mainline DHT"](https://www.cs.helsinki.fi/u/lxwang/publications/P2P2013_13.pdf), IEEE P2P 2013*

They also estimated that roughly 10 million users joined and left each day. No academic study has measured it since. The newest figure is commercial and measures something else: IPinfo counted 90,314,049 distinct IP addresses seen on the DHT over the 30 days before 2026 December 3, which counts addresses that change, not computers online at once.

### Kademlia beyond BitTorrent

Kademlia became the default way to build a network with no center, and the networks built on it describe it in their own terms. IPFS's DHT descends through Coral, which Mazières co-wrote in 2004, and the IPFS paper of 2022 describes its changes "Based on our practical experiences with the live network"; Maymounkov himself joined Protocol Labs, the company behind IPFS, as a research scientist in 2020. Ethereum's node discovery uses it, and Felix Lange wrote its rationale in 2019: "We believe that most issues with simple Kademlia can be overcome by careful programming and the benefits of a simple design outweigh the cost and risks of maintaining a more complex system." Tox, Jami's OpenDHT, which began from Chroboczek's `dht`, and Holepunch's HyperDHT use it too. Not everyone stayed: I2P switched its Kademlia off in 2006 ("Kademlia just wouldn't work. It was a nice idea, but not for a hostile and fluid environment," as its developer jrandom put it), and Storj removed it in 2019.

The mainline DHT itself carries more than torrents now. BitTorrent Sync used a DHT to find peers in 2013, and since 2023 [Nuh](https://nuh.dev/)'s Pkarr has stored signed DNS records in the mainline DHT through BEP 44, so that a public key can act as a domain name with no registrar.

### What lasted

Andrew Loewenstern, asked in 2015 what he would change, deferred to BitTorrent's author:

> There are a couple of BEPs (Bittorrent Enhancement Proposal) for addressing some design decisions but as [BitTorrent creator] Bram Cohen says, 'the DHT works,' so I'd rather go make something else cool.
>
> *Andrew Loewenstern, TorrentFreak, 2015 June 7*

The paper filed under "Miscellaneous" in 2002 had, by Maymounkov's 2013 count, been "picked up by various communities at an unprecedented speed," and its algorithm, with the paper's numbers adjusted and its details filled in by people who ran it, holds tens of millions of computers together today. Its authors went on to other work that grew from the same years. Maymounkov finished a PhD at MIT, joined Protocol Labs, and now works on Project Thruput with Mazières. Mazières moved to Stanford, where he is a professor of computer science, and in 2014 co-founded the Stellar Development Foundation with Jed McCaleb, who had approached him about it that June. McCaleb, after eDonkey and Overnet, also co-founded Ripple, and in 2021 founded Vast, a company building space stations, where he is board chair. The misspelling of the paper's name found on Khashmir's home page in 2003 is still in the first paragraph of BEP 5.

## How it works

The second part of this article, still to be written, explains the mainline DHT at the level of its code, and these are its notes.

**Purpose.** Take a reader who knows software development and networking basics but is new to DHTs entirely, and bring them to an accurate, real-world understanding of how the mainline BitTorrent DHT actually operates. High level, but complete and correct: not a toy model, the real thing, with the real numbers and the reasons behind them, walked through a real implementation by file and function name.

**Concept.** What a distributed hash table is and why "distributed"; 160-bit node IDs and info hashes in one address space; the XOR metric and why it makes routing work; the routing table of k-buckets, bucket splitting, and eviction; the four KRPC queries, `ping`, `find_node`, `get_peers`, and `announce_peer`, bencoded over UDP; iterative lookup with α parallel queries converging in log(N) steps; write tokens on `announce_peer`; replication on the k closest nodes.

**Implementation.** The code ftorrent runs is libtorrent-rasterbar, also what qBittorrent and [dht.ftorrent.com](https://github.com/zootella/ftorrent/blob/master/open/dht/README.md) use. The real constants and the reason for each: k, α, the 160-bit space, bucket refresh, node liveness, peer expiry and re-announce, token validity, and the number of peers returned.

**Use.** How a client uses the DHT for trackerless magnet links, the DHT bit in the handshake and the `PORT` message, and the bootstrap order; what the DHT can and can't do for a browser tab; and BEP 44 turning the DHT into a general signed key-value store.

## References

1. Maymounkov, P., and Mazières, D. *Kademlia: A Peer-to-peer Information System Based on the XOR Metric.* IPTPS 2002, LNCS 2429, pp. 53–65. https://pdos.csail.mit.edu/~petar/papers/maymounkov-kademlia-lncs.pdf ; workshop version https://www.scs.stanford.edu/~dm/home/papers/kpos.pdf
2. Kademlia project page, NYU, 2002–2003, archived copy. https://web.archive.org/web/20020604232531id_/http://kademlia.scs.cs.nyu.edu:80/
3. Clayton, R. *Workshop Report for IPTPS'02.* 2002. https://www.cl.cam.ac.uk/~rnc1/IPTPS02Report.pdf
4. Stoica, I., Morris, R., Karger, D., Kaashoek, M. F., and Balakrishnan, H. *Chord: A Scalable Peer-to-peer Lookup Service for Internet Applications.* SIGCOMM 2001. https://doi.org/10.1145/383059.383071
5. Maymounkov, P. *Kademlia—my biggest contribution by far.* 2013 March 17, archived copy. https://web.archive.org/web/20130322031029id_/http://www.maymounkov.org:80/kademlia
6. McCaleb, J. Interview with Ratiatum, 2002 May 3, archived copy. https://web.archive.org/web/20030224034403id_/http://www.ratiatum.com:80/dossier.php?dossier=3&page=2
7. eDonkey2000. *News archive,* 2002–2004, archived copy. https://web.archive.org/web/20060821140907id_/http://www.edonkey2000.com:80/archive.html
8. IPTPS '03. *Program.* Berkeley, 2003 February 20–21. http://iptps03.cs.berkeley.edu/program.html
9. Freedman, M. J., and Mazières, D. *Sloppy hashing and self-organizing clusters.* IPTPS '03. https://www.cs.princeton.edu/~mfreed/docs/coral-iptps03.pdf
10. Bhagwan, R., Savage, S., and Voelker, G. M. *Understanding Availability.* IPTPS '03. https://cseweb.ucsd.edu/~voelker/pubs/avail-iptps03.pdf
11. Yagan, S. Written testimony, Senate Judiciary Committee hearing *Protecting Copyright and Innovation in a Post-Grokster World,* 2005 September 28. https://www.judiciary.senate.gov/imo/media/doc/yagan_testimony_09_28_05.pdf
12. Holz, T., Steiner, M., Dahl, F., Biersack, E., and Freiling, F. *Measurements and Mitigation of Peer-to-Peer-based Botnets: A Case Study on Storm Worm.* USENIX LEET 2008. https://www.usenix.org/legacy/event/leet08/tech/full_papers/holz/holz_html/
13. eMule project. *News,* 2003–2008. https://www.emule-project.com/home/perl/news.cgi?l=1
14. Stutzbach, D., and Rejaie, R. *Improving Lookup Performance over a Widely-Deployed DHT.* IEEE INFOCOM 2006. https://www.cs.uoregon.edu/Reports/TR-2005-005.pdf
15. Steiner, M., En-Najjary, T., and Biersack, E. W. *A Global View of KAD.* ACM IMC 2007. https://doi.org/10.1145/1298306.1298323
16. Jones, B. *BitTorrent's DHT Turns 10 Years Old.* TorrentFreak, 2015 June 7. https://torrentfreak.com/bittorrents-dht-turns-10-years-old-150607/
17. Loewenstern, A., and Swartz, A. *Khashmir.* SourceForge, 2002–2003; CVS history at https://github.com/wiedi/khashmir
18. Azureus. *What's new in 2.3.0.0.* 2005 May, archived copy. https://web.archive.org/web/20050503161220id_/http://azureus.sourceforge.net/whatsnew2300.php
19. BitTorrent, Inc. *BitTorrent Goes Trackerless.* 2005 May, archived copy. https://web.archive.org/web/20050520004625id_/http://www.bittorrent.com:80/trackerless.html
20. Loewenstern, A., and Norberg, A. *DHT Protocol.* BEP 5. https://www.bittorrent.org/beps/bep_0005.html
21. LimeWire wiki. *Mojito.* Archived 2008. https://web.archive.org/web/20080305074633id_/http://wiki.limewire.org:80/index.php?title=Mojito
22. Wolchok, S., Hofmann, O. S., Heninger, N., Felten, E. W., Halderman, J. A., Rossbach, C. J., Waters, B., and Witchel, E. *Defeating Vanish with Low-Cost Sybil Attacks Against Large DHTs.* NDSS 2010.
23. Wang, L., and Kangasharju, J. *Real-World Sybil Attacks in BitTorrent Mainline DHT.* IEEE Globecom 2012; and *Measuring Large-Scale Distributed Systems: Case of BitTorrent Mainline DHT.* IEEE P2P 2013. https://www.cs.helsinki.fi/u/lxwang/publications/P2P2013_13.pdf
24. Norberg, A. *DHT Security extension.* BEP 42. https://www.bittorrent.org/beps/bep_0042.html
25. Norberg, A. *DHT Bootstrap Update.* BitTorrent Engineering Blog, 2013 December 19. https://engineering.bittorrent.com/2013/12/19/dht-bootstrap-update/
26. Norberg, A. *DHT bootstrap node.* libtorrent blog, 2016 September 4. https://blog.libtorrent.org/2016/09/dht-bootstrap-node/
27. bittorrent.org. *Index of BEPs,* including BEPs 32, 33, 43, 44, 45, 46, and 51. https://www.bittorrent.org/beps/bep_0000.html
28. Crosby, S. A., and Wallach, D. S. *An Analysis of BitTorrent's Two Kademlia-Based DHTs.* Rice University TR07-04, 2007.
29. Trautwein, D., et al. *Design and Evaluation of IPFS.* SIGCOMM 2022. https://arxiv.org/abs/2208.05877
30. Lange, F. *discv5 rationale.* Ethereum devp2p, 2019. https://github.com/ethereum/devp2p/blob/master/discv5/discv5-rationale.md
31. Wolchok, S., and Halderman, J. A. *Crawling BitTorrent DHTs for Fun and Profit.* USENIX WOOT 2010. https://www.usenix.org/legacy/event/woot10/tech/full_papers/Wolchok.pdf
32. The 8472. *DHT Infohash Indexing.* BEP 51. https://www.bittorrent.org/beps/bep_0051.html
33. Seidenberger, Pursell, and Maiti. *MagnetDB.* ICWSM 2025. https://arxiv.org/abs/2501.09275
