
_ftorrent/docs/research/dht/README.md [docs.ftorrent.com/how-the-dht-works](https://docs.ftorrent.com/how-the-dht-works.html)_

# A mainline DHT node, written to be read

> Prepared by [Claude Code](https://claude.ai/code) using Fable 5.2
> <br>Created: 2026-Dec
> <br>Last reviewed: 2026-Dec
> <br>Python: 3.9 through 3.15
> <br>libtorrent: 2.1.1

This folder is the companion to an article, [How the Mainline DHT Works](https://docs.ftorrent.com/how-the-dht-works.html). It holds a complete node for BitTorrent's mainline DHT in thirteen short Python files, and the article's second half walks through it part by part, with something to run at each step. Start there, and read with a terminal open in this folder.

The node is the real protocol as clients speak it today: it joins the live network, finds the peers for a torrent, announces, and answers other nodes, and we tested it against libtorrent 2.1.1. It is a teaching program, pinned to the day it was written, and not software we maintain the way we maintain the tracker or the client.

It needs [Python 3](https://www.python.org/), 3.9 or later, and nothing else.

```
python3 test.py
python3 dht.py
```

The first runs the tests, which use no network. The second joins the DHT and reports on its routing table until you press ctrl+c. The comment at the top of [`dht.py`](./dht.py) lists every command.

The code is published under the repository's license, GPL 3.0, and the article's text under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
