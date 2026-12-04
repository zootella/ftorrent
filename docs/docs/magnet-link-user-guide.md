---
title: Magnet Link User Guide
description: How to read a magnet link, what happens between the click and the download, every parameter and what each client does with it, how to write and share links that work everywhere, and why some never finish. Then the history of how a proposal written in one week of 2002 for Gnutella came to name the torrents people share today.
---

# Magnet Link User Guide

> Prepared by [Claude Code](https://claude.ai/code) using Opus 5.5
> <br>Published: 2026 December 3
> <br>Revised: 2026 December 3
> <br>Cite as: ftorrent. *Magnet Link User Guide.* December 2026. https://docs.ftorrent.com/magnet-link-user-guide.html
> <br>Keywords: magnet links, BitTorrent, BEP 9, metadata exchange, info hash, Gnutella, history of peer-to-peer

A magnet link names a torrent by the hash of its contents and nothing else. It holds no file list, no piece hashes, and no server that has to stay up, so it fits in a chat message, survives being copied between programs, and keeps working as long as anyone anywhere is sharing the files it names. The rest of the link, the name, the trackers, the web addresses, is help for finding them faster.

This article has two parts. The first is a guide for people who use magnet links: how to read one, what a client does with it from the click to the first byte, every parameter and how each client treats it, how to write links that work everywhere, and what to do when one never finishes. The second part is the history: how a proposal written for Gnutella in one week of June 2002, and revised once, came to name the torrents people share today.

The guide was checked against the specifications and against the source code of the clients most people run, at these versions: libtorrent 2.0.16 and 2.1 (the engine inside qBittorrent 5.3.1, Deluge 2.2.0, and ftorrent's desktop client), Transmission 4.1.4, WebTorrent 3.0.21, aria2 1.37.0, and BiglyBT 4.2.0.0. µTorrent and BitComet are closed source and appear only where their behavior is documented.

## Reading a magnet link

Here is the magnet link libtorrent 2.1.1 writes for Debian 13.8's network installer:

<div class="breakout">

```text
magnet:?xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495&dn=debian-13.8.0-amd64-netinst.iso&tr=http%3a%2f%2fbttracker.debian.org%3a6969%2fannounce&ws=https%3a%2f%2fcdimage.debian.org%2fcdimage%2frelease%2f13.8.0%2famd64%2fiso-cd%2fdebian-13.8.0-amd64-netinst.iso&ws=https%3a%2f%2fcdimage.debian.org%2fcdimage%2farchive%2f13.8.0%2famd64%2fiso-cd%2fdebian-13.8.0-amd64-netinst.iso
```

</div>

Split at each `&` and with the percent-encoding decoded, it reads:

<div class="breakout">

```text
magnet:?
xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495
dn=debian-13.8.0-amd64-netinst.iso
tr=http://bttracker.debian.org:6969/announce
ws=https://cdimage.debian.org/cdimage/release/13.8.0/amd64/iso-cd/debian-13.8.0-amd64-netinst.iso
ws=https://cdimage.debian.org/cdimage/archive/13.8.0/amd64/iso-cd/debian-13.8.0-amd64-netinst.iso
```

</div>

- `magnet:?` is the scheme followed directly by a query, with no host and no path. It looks odd, and the scheme's 2002 specification says so: "Yes, it looks a little strange to have the "?" right after the ":", but by my reading of the relevant URL/URI RFCs, that fits the recommended common URI syntax well."
- `xt`, the exact topic, is the only required parameter. `urn:btih:` says the topic is a BitTorrent info hash, and the 40 hex digits are the SHA-1 hash of the torrent's info dictionary, the part of a .torrent file that lists the files and the hash of every piece.
- `dn`, the display name, is what the client shows until it has the info dictionary, which carries the real name.
- `tr` is a tracker. Its URL is percent-encoded so that its own `:` and `/` and any `&` can't be mistaken for the link's structure.
- `ws` is a web seed: an HTTP address that serves the same file, which the client can download pieces from like any other peer. Debian lists two, where the image lives now and where it will live once this release is archived.

The rule underneath every magnet link is that the hash is the identity and everything else is a hint. A client accepts an info dictionary from anyone, a peer it has never met or a web server, because it checks the dictionary against the hash before using it, and then checks every piece against the dictionary. A wrong name, a dead tracker, or a stale web seed can make a magnet slow or stop it from working, but none of them can make it download the wrong files.

## Opening a magnet link

### From the click to the client

A web page can't open a BitTorrent client by itself. When you click a magnet link, the browser asks the operating system which program handles the `magnet` scheme, usually asks you to confirm, and passes the whole link to that program. Each platform keeps one default handler:

- **Windows.** A program declares itself by adding a `magnet` key under `HKEY_CLASSES_ROOT` with an empty `URL Protocol` value and a command to run. Since Windows 8, programs can't make themselves the default: you choose in Settings, under Apps and then Default apps, and Windows records the choice in a `UserChoice` key protected by a hash that installers can't forge. That's why qBittorrent's Windows options page no longer has a checkbox for magnet links, only a button that opens the Default apps page.
- **macOS.** A program declares the scheme in its `Info.plist` under `CFBundleURLTypes`, and Launch Services delivers the link as an Apple event. macOS has no setting for which program opens a scheme, so clients carry their own button: in Transmission's preferences it's "Accept magnet links: Set Default Application". From macOS 12 the system asks you to confirm the change. When several clients claim `magnet` and none has been chosen, Apple's documentation says Launch Services picks one "in an unspecified manner," so installing a second client can change which one opens your links.
- **Linux desktops.** A program lists `x-scheme-handler/magnet` in the `MimeType` line of its `.desktop` file, and the default lives in `mimeapps.list`. GNOME's Settings has no entry for it, so the terminal is the place to look and to change it:

  ```sh
  xdg-mime query default x-scheme-handler/magnet
  xdg-mime default org.qbittorrent.qBittorrent.desktop x-scheme-handler/magnet
  ```

  Transmission's GTK client makes itself the handler when it starts and finds none set.
- **Android.** An app declares an intent filter for the `magnet` scheme, and when more than one app does, Android shows a chooser.
- **iOS and iPadOS.** Apps declare the scheme the same way as on the Mac. When two claim it, Apple calls the outcome "undefined," and there's no way to choose.

Browsers add a step of their own: before handing a link to another program they ask, and they can remember an "always allow" per site. A web page can also become the handler itself: `magnet` is on the HTML standard's list of schemes a page may claim with `navigator.registerProtocolHandler()`, which works in Chrome, Edge, and Firefox on the desktop, not in Safari, and not in Chrome on Android. The page receives the magnet percent-encoded a second time, so `%3A` inside it arrives as `%253A`.

None of this one-handler machinery is what the scheme's author designed. The 2002 proposal had every installed program run a small web server on a port from 45100 to 45199, and a magnet click would show a page listing what each program offered to do, so no program would ever have to own the scheme. By the author's own account, nobody but him built it, yet BiglyBT still runs that listener today. Part two tells that story.

### Finding peers

The client now has a hash and maybe some hints. It looks for peers in every way it can at once:

- **Trackers** from the `tr` parameters, asked in the usual way.
- **The DHT**, the distributed hash table that BitTorrent clients run among themselves. By default libtorrent searches it even when the link has working trackers. A client on its first run has no DHT contacts yet and starts from a few names built into it: qBittorrent's are `dht.libtorrent.org:25401`, `dht.transmissionbt.com:6881`, and `router.bt.ouinet.work:6881`, and Transmission reads a `dht.bootstrap` file from its configuration folder first, if you've written one.
- **Peer exchange and local discovery**, once a first peer is connected or one turns up on the local network.
- **Trackers the client adds for you.** While qBittorrent fetches a magnet's metadata it adds the trackers from your "Automatically add these trackers to new downloads" list, and BiglyBT adds `udp://tracker.opentrackr.org:1337/announce` by default.

A DHT search for a hash also announces you as a peer for it, before you have a single byte. This is why a magnet can show thirty peers and make no progress: many of them are other people who clicked the same link and have nothing to give yet.

### Fetching the metadata

With peers connected, the client asks them for the info dictionary, which the BitTorrent specifications call the metadata. Two extensions do this:

- **The extension protocol** ([BEP 10](https://www.bittorrent.org/beps/bep_0010.html)) is announced by one bit in the BitTorrent handshake, `reserved_byte[5] & 0x10`. Peers that set it then exchange a bencoded dictionary listing the extensions each one speaks, and a peer that already has the metadata adds `metadata_size`, its length in bytes.
- **The metadata extension** ([BEP 9](https://www.bittorrent.org/beps/bep_0009.html)), named `ut_metadata` in that dictionary, moves the info dictionary in blocks of 16 KiB with three messages: request, data, and reject. A peer that doesn't have the whole dictionary must reject every request, because it can't prove that what it has is right.

When every block has arrived, the client hashes the assembled dictionary, SHA-1 for the `btih` and SHA-256 for a v2 `btmh`, and accepts it only on a match. A single block can't be checked by itself, so when the whole fails, the client can't tell which peer sent bad data. libtorrent's answer is to set aside every peer that contributed for 20 to 70 seconds and try again with others.

The info dictionary is mostly piece hashes. Debian's netinst torrent is a 61,108-byte file, and 60,738 of those bytes are its info dictionary: four blocks, nearly all of it the 3,032 twenty-byte hashes of its pieces. Everything else in a .torrent file lives outside the info dictionary and never travels this way: the tracker tiers, the web seeds in `url-list`, the comment, the creation date, and the name of the program that made it. A v2 torrent's piece layers live outside it too, and come separately from peers.

Until the metadata arrives, qBittorrent shows the torrent as "Downloading metadata", Transmission as "Magnetized transfer - retrieving metadata", and Deluge as plain "Downloading". The name shown is the link's `dn`, or the hash if there isn't one.

### When a magnet never finishes

No engine gives up on a magnet. libtorrent, Transmission, and qBittorrent have no metadata timeout at all, and BiglyBT's setting defaults to "0: infinite". Deluge's 30 seconds applies only to the preview in its add dialog. So a magnet that can't get its metadata waits forever, and the reason is one of these:

- **No peer source works.** The link has no trackers, or only dead ones, and the DHT is switched off, can't bootstrap, or is blocked because the network or a proxy doesn't carry UDP. People who use private trackers often switch the DHT off globally, which strands every public magnet without a live tracker.
- **The peers it finds don't have the metadata.** They're other magnet users, or the seeds are unreachable.
- **The torrent is private**, which the next section explains.
- **The metadata is too big for the engine.** libtorrent's limit is 30 MiB and WebTorrent's 10 MB. libtorrent records an oversized offer only in a peer log line, so the application sees an endless wait.
- **The client is in a web page.** WebTorrent in a browser can reach only WebRTC peers, through WebSocket trackers, and has no DHT. A magnet made for desktop clients usually has neither.

What fixes it: add a tracker that answers, turn the DHT on, make sure the client's listening port is reachable, or get the .torrent file. qBittorrent accepts a .torrent for a magnet that's already in its list and fills in the metadata from it.

### Private torrents

A torrent is private when its info dictionary contains `private=1`, and [BEP 27](https://www.bittorrent.org/beps/bep_0027.html) then forbids the DHT, peer exchange, and local discovery. The flag is inside the info dictionary, which a magnet doesn't carry, so until the metadata arrives a magnet for a private torrent behaves as a public one: it announces its hash to the DHT and to the local network. Arvid Norberg, libtorrent's author, [put the consequence plainly](https://github.com/bittorrent/bittorrent.org/issues/71):

> In either case though, your IP and port is a critical secret for private torrents. As soon as you announce once you've lost.

And the metadata usually never arrives. libtorrent, Transmission, BiglyBT, and µTorrent won't serve a private torrent's info dictionary to anyone, by convention, since no BEP requires it. WebTorrent and rTorrent's libTorrent do serve it, which is why magnets for well-seeded private torrents sometimes work. For a private torrent, use the .torrent file.

## Every parameter

A magnet link's parameters come from three places: [BEP 9](https://www.bittorrent.org/beps/bep_0009.html), BitTorrent's specification of the link; the scheme's original 2002 draft; and practice that no document ever settled.

| Parameter | Meaning | Defined by |
|---|---|---|
| `xt` | Exact topic: the info hash, `urn:btih:` for v1 and `urn:btmh:` for v2 | BEP 9 (the 2002 draft for `xt` itself) |
| `dn` | Display name | BEP 9 and the 2002 draft |
| `tr` | Tracker | BEP 9 |
| `x.pe` | A peer to connect to | BEP 9 |
| `so` | Select only these files | BEP 53, a draft |
| `ws` | Web seed | No specification |
| `xs` | Exact source, read as a URL for the .torrent file | No specification |
| `as` | Acceptable source, read two different ways | No specification |
| `xl` | Exact length in bytes | No specification |
| `kt`, `mt` | Keyword topic, manifest topic | The 2002 draft; unused |

### xt: the info hash

`xt=urn:btih:` is followed by the v1 info hash, the SHA-1 of the info dictionary: 20 bytes, written as 40 hexadecimal digits. Every client also reads it written as 32 characters of base32, the form the magnet scheme used before BitTorrent adopted it. These two lines name the same Debian torrent:

```text
magnet:?xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495
magnet:?xt=urn:btih:45NBU24SFAK5MTH2TOEQIIENHKCRINEV
```

BEP 9's first draft specified base32 only, and in May 2008 BitTorrent's Greg Hazel changed it to hex, keeping base32 "for compatability with existing links in the wild." Part two tells how hex won. Deluge still writes base32 when you add a torrent by bare hash in its dialog.

`xt=urn:btmh:` carries the v2 info hash of [BitTorrent v2](https://www.bittorrent.org/beps/bep_0052.html), the SHA-256 of the info dictionary, as a multihash: the prefix `1220` says SHA-256 (`0x12`) and 32 bytes (`0x20`), and 64 hex digits follow. A hybrid torrent, one that is both v1 and v2 at once, gets both in the same link. This is libtorrent's test torrent:

<div class="breakout">

```text
magnet:?xt=urn:btih:631a31dd0a46257d5078c0dee4e66e26f73e42ac&xt=urn:btmh:1220d8dd32ac93357c368556af3ac1d95c9d76bd0dff6fa9833ecdac3d53134efabb&dn=bittorrent-v1-v2-hybrid-test
```

</div>

The two hashes name two swarms over the same files: v1 clients meet on the first, v2 clients on the second, and libtorrent joins both. Trackers, the DHT, and the handshake have room for only 20 bytes, so for those a v2 hash is cut to its first 20 bytes, here `d8dd32ac93357c368556af3ac1d95c9d76bd0dff`.

Support for v2 is narrow. Only libtorrent 2.x, and so qBittorrent built on it, and BiglyBT accept a magnet with only a `btmh`. Transmission, WebTorrent, aria2, and Deluge reject one outright, and with a hybrid link they use only the v1 hash. Two details surprise experts:

- libtorrent accepts a `btih` that is really a v2 hash cut to 20 bytes, and BiglyBT writes exactly that for v2-only torrents. Other clients would find the swarm with such a link and then reject the metadata, because its SHA-1 doesn't match.
- Adding a v1-only magnet and a v2-only magnet for the same hybrid torrent puts both into libtorrent's `duplicate_torrent` error once the metadata arrives. Remove one and resume the other.

Links from other file-sharing systems can carry other `xt` topics beside the BitTorrent one, `urn:sha1:`, `urn:md5:`, `urn:ed2k:`, or `urn:tree:tiger:`. BitTorrent clients ignore them, except that BiglyBT will look up a link whose only topic is `urn:sha1:` as though it were an info hash. When `xt` repeats, aria2 uses the first valid one and every other client the last.

### dn: the display name

`dn` is the name shown until the metadata arrives. For a torrent of one file it's that file's name, extension and all, like `debian-13.8.0-amd64-netinst.iso`, and for a torrent of many files it's the folder's name. It is never the name the files are saved under, which comes from the info dictionary. Only BiglyBT has an option, off by default, to rename a download to its `dn`.

The 2002 draft encodes values the way web forms do, with `+` for a space, and BEP 9 says nothing. The clients split:

| A name in the link | libtorrent, qBittorrent, Deluge, BiglyBT | Transmission, aria2 | WebTorrent |
|---|---|---|---|
| `dn=File+Name.zip` | File Name.zip | File+Name.zip | File Name.zip |
| `dn=File%20Name.zip` | File Name.zip | File Name.zip | File Name.zip |
| `dn=C%2B%2B` | C++ | C++ | `C` and two spaces |

So write spaces as `%20` and a real plus as `%2B`, and every client reads the name correctly except WebTorrent, which turns every `+`, even an encoded one, into a space. WebTorrent itself writes spaces as `+`, so its links show plus signs in Transmission and aria2.

### tr: trackers

Each `tr` names one tracker, and BEP 9 allows as many as you like. Its URL has to be percent-encoded: `&` and `#` without fail, because every parser splits the link on `&` and a `#` ends it; `+` as `%2B`, because libtorrent, Deluge, and BiglyBT read a bare `+` as a space; and `=` as `%3D`, because WebTorrent drops any parameter whose value contains one. Encoding every character except letters, digits, and `-._~` is read correctly by every client. Debian's tracker, written that way:

```text
tr=http%3A%2F%2Fbttracker.debian.org%3A6969%2Fannounce
```

What each client accepts:

- libtorrent takes `http`, `https`, and `udp` trackers. It drops WebSocket trackers (`ws://` and `wss://`, which browser clients use) in the 2.0 releases, and keeps them in 2.1 builds with WebRTC support. Since 2.0.13 it also drops any tracker URL that contains a space after decoding, which is where a `+` in a tracker's address goes wrong.
- Transmission takes `http`, `https`, and `udp`, and drops duplicates that differ only by spelling, so `http://t.example/announce` and `http://t.example:80/announce` count as one.
- WebTorrent takes every kind, and in a browser it can use only the WebSocket ones.

A .torrent file can group trackers into tiers, tried in order, and a magnet can't. Each client rebuilds the list its own way. libtorrent makes every `tr` its own tier and by default announces tier by tier, stopping at the first that answers. qBittorrent parses the same way but announces to every tracker at once. Deluge puts them all in one tier and uses one at a time. Transmission puts trackers with the same host and path in one tier, so `udp://t.example:1337/announce` and `http://t.example/announce` share one.

Some links number their trackers, `tr.1=`, `tr.2=`, after an example in the 2002 draft. libtorrent, Transmission, and Deluge read them as trackers. WebTorrent, aria2, and BiglyBT ignore them.

### ws, xs, and as: sources on the web

None of these three has a specification, and the clients that read them disagree.

`ws` is a web seed, the magnet form of the `url-list` key that [BEP 19](https://www.bittorrent.org/beps/bep_0019.html) defines for .torrent files. A URL ending in `/` is a folder, to which the client adds the torrent's name and each file's path, and any other URL is the file itself. A web seed is useless until the metadata arrives, because the client needs the piece boundaries and hashes to check what it downloads. libtorrent, qBittorrent, WebTorrent, and BiglyBT use `ws`. Deluge and aria2 ignore it. Transmission 4.1 reads it and then loses the web seeds when the metadata arrives, a regression from 4.0.6 that a user [reported on 2026 December 2](https://github.com/transmission/transmission/issues/9294).

`xs` is read by WebTorrent and BiglyBT as the address of the .torrent file. They fetch it while also asking peers, and discard it if its hash doesn't match the link. libtorrent and Transmission ignore it, and their issue trackers each have a request, [libtorrent's from 2025](https://github.com/arvidn/libtorrent/issues/7929) and [Transmission's from 2017](https://github.com/transmission/transmission/issues/317), to use it.

`as` is where the clients part ways. WebTorrent treats it as a web seed for the files. BiglyBT treats it as the address of a .torrent, the same as `xs`. Transmission declined to guess in 2009, and libtorrent ignores it. A link that uses `as` for one meaning will be misread by the client that holds the other, so leave it out of links you write.

### x.pe: a peer

`x.pe` names one peer to connect to directly, as `hostname:port`, `ipv4:port`, or `[ipv6]:port`, and BEP 9 says to include it only if the client knows its own public address and that it's reachable. Its job is to let two clients exchange metadata with no tracker or DHT at all. The name carries a little history: The 8472 proposed it as `peer` on 2016 May 16 and renamed it within hours to follow the 2002 draft's rule that experimental parameters start with `x.`, and Steven Siloti merged it into BEP 9 the same day.

libtorrent reads it, but only with an IP address literal, not a hostname, and with IPv6 brackets written raw. WebTorrent reads it. Transmission, Deluge, aria2, and BiglyBT ignore it, and BiglyBT writes its own `xsource=` instead. Almost no client writes it: libtorrent's builder emits it only when the calling application supplies peers.

### so: select only

`so` lists the files to download by their index in the torrent's file list, counting from zero, with ranges: `so=0,2,4,6-8`. It's defined in [BEP 53](https://www.bittorrent.org/beps/bep_0053.html), still a draft, and lets a link point into one part of a large collection. libtorrent, and so qBittorrent, and WebTorrent use it; Transmission, Deluge, aria2, and BiglyBT ignore it. libtorrent skips the whole parameter if it contains any character other than digits, commas, and hyphens, and ignores indices above 10,000. Pad files, which some torrents use to align files to pieces, take index numbers too.

### xl, kt, mt, and parameters of one client

- `xl`, the exact length in bytes, has no specification and no client reads it. qBittorrent writes it, from a change merged in December 2024, as the total size including pad files.
- `kt` (a keyword search) and `mt` (a link to a list of other links) come from the 2002 draft, and no BitTorrent client acts on either.
- `dht=host:port` is libtorrent's own way to name a DHT node to start from.
- BiglyBT writes and reads its own `xsource` (peers), `fl` (a .torrent URL), `net` (which networks to use, such as I2P or Tor), and `tag`.
- qBittorrent, Transmission, and WebTorrent also accept a bare hash with no `magnet:?` at all.

### Which clients read what

<div class="breakout">

| | libtorrent 2.0, qBittorrent | Deluge | Transmission 4.1 | WebTorrent | aria2 | BiglyBT |
|---|---|---|---|---|---|---|
| `btih` hex or base32 | yes | yes | yes | yes | yes | yes |
| `btmh` only (v2) | yes | not a magnet | rejected | rejected | rejected | yes |
| Hybrid, both hashes | both swarms | v1 only | v1 only | v1 only | v1 only | v1 preferred |
| `+` in `dn` | space | space | plus | space | plus | space |
| `tr` over `udp`, `http`, `https` | yes | yes | yes | yes | yes | yes |
| `tr` over `wss` | dropped | passed on, fails | dropped | yes | passed on, fails | yes |
| `tr.1` | yes | yes | yes | no | no | no |
| `ws` | yes | no | lost when metadata arrives | yes | no | yes |
| `xs` | no | no | no | yes | no | yes |
| `as` | no | no | no | as a web seed | no | as a .torrent |
| `x.pe` | IP literals only | no | no | yes | no | no |
| `so` | yes | no | no | yes | no | no |
| Parameter names | any case | lowercase | lowercase | lowercase | lowercase | any case |

</div>

Deluge differs from the other libtorrent clients because it parses magnet links with its own code when you add one, which reads only the hash, the name, and the trackers.

## Writing and sharing magnet links

### Encoding that every client reads

- Write `magnet:?xt=urn:btih:` and every parameter name in lowercase. libtorrent and BiglyBT accept any case, and the other clients don't.
- Percent-encode every value except letters, digits, and `-._~`. Either case of hex digits works: libtorrent writes `%3a`, against the URI standard's advice to use uppercase, and everyone reads both.
- Write spaces as `%20`, never `+`.
- Put `xt` first. If something goes wrong further along, the hash survives.

The trap that catches the most people is `&amp;`, the way HTML writes an ampersand, which appears when a link is copied out of a web page's source or a feed. libtorrent 2.1.1 reads this link:

<div class="breakout">

```text
magnet:?xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495&amp;dn=Debian+netinst&amp;tr=http%3a%2f%2fbttracker.debian.org%3a6969%2fannounce
```

</div>

as the right hash with no name and no trackers, and reports no error, because `amp;dn` and `amp;tr` are parameters it doesn't know. Transmission and WebTorrent lose the same things. With `xt` after an `&amp;`, libtorrent rejects the link for a missing hash.

On a command line, quote the link. In bash an unquoted magnet runs without complaint: each `&` sends what came before it to the background, so the client receives only the hash, and `dn=` and `tr=` become shell variables. zsh stops with "no matches found", because of the `?`. Single quotes work in both:

<div class="breakout">

```sh
transmission-remote -a 'magnet:?xt=urn:btih:e75a1a6b922815d64cfa9b8904208d3a85143495&dn=debian-13.8.0-amd64-netinst.iso'
```

</div>

### What you get when you copy one

No client hands back the link you gave it. Each builds a new one from what it knows at that moment:

- **qBittorrent** writes both hashes when it has them, `dn` from the name it displays, which follows your rename, `xl` once it has the metadata, every tracker, and every web seed.
- **Transmission** writes only the v1 hash, the name, every tracker, and every web seed. It never writes `btmh`, so a hybrid torrent copied from Transmission loses its v2 hash.
- **Deluge** uses libtorrent's builder: both hashes, the name, the trackers, and the web seeds.
- **BiglyBT** writes the main tracker and only the first tracker of each tier, adds `net=` and `tag=`, and by default, for torrents you're sharing, adds your own public addresses as `xsource=`.
- **WebTorrent** adds its own default trackers to the ones the link had.

None of them keeps `x.pe`, `so`, `xs`, `as`, or tiers. So the hash in a copied link can differ from the one you pasted, in three ways that all name the same torrent: base32 against hex, a v1 hash against a v2 one once the metadata shows the torrent is hybrid, and the truncated v2 hash BiglyBT writes for v2-only torrents.

### Publishing a magnet for your own torrent

- Include `xt`, both hashes if the torrent is hybrid.
- Include `dn`, so the waiting is less mysterious.
- Include two to four trackers that answer, over UDP and HTTPS, and a WebSocket tracker if you want browser clients to join. Each tracker adds 50 to 60 characters.
- Include `ws` if you serve the files over HTTP, and `xs` pointing to your .torrent file, for WebTorrent and BiglyBT.
- Leave out `as`, `xl`, `kt`, and `mt`.
- Publish the .torrent file beside the link, for the reasons in the next section.

### Where long links break

Operating systems pass long arguments without trouble, from 32,767 characters on Windows to a megabyte on macOS. The limits that cut magnets off belong to the programs links travel through. Counting a 60-character `xt` and 56 characters for each encoded UDP tracker:

| Where | Characters | Trackers that fit |
|---|---:|---:|
| A post on X | 280 | 3 |
| A post on Mastodon, which counts a magnet at full length | 500 | 7 |
| An email line, by RFC 5322 | 998 | 16 |
| A Discord message | 2,000 | 34 |
| Chrome on Windows, through version 140 | 2,046 | 35 |

Chrome on Windows silently dropped any link to another program longer than 2,046 characters, until version 141 turned the limit off: you clicked "Open" and nothing happened. Some sites refuse magnet links altogether. GitHub strips them from Markdown and HTML, Discourse strips them unless an administrator allows the scheme, and old Reddit never made them clickable. qBittorrent's "Download from URLs" box treats each line as a separate link, so a magnet that wrapped onto two lines becomes a shorter magnet and a line of junk.

## A magnet or a .torrent file

A magnet is one line of text that works anywhere text goes. A .torrent file is the whole description in one download. The difference is what each carries before you meet a peer:

| | Magnet | .torrent |
|---|---|---|
| The hash that names the torrent | yes | computed from the file |
| File list, sizes, piece hashes | after the metadata arrives | yes |
| Private flag | after the metadata arrives | yes |
| Trackers | as `tr`, without tiers | yes, with tiers |
| Web seeds | as `ws`, which some clients ignore or lose | yes, in `url-list` |
| Comment, creation date, creating program | never | yes |
| v2 piece layers | from peers, later | yes |
| Works with no peers online | no | yes, with a web seed |

WebTorrent's demo torrent of the film *Sintel* shows the difference. Its magnet and .torrent list the same eight trackers, but the file's tiers put a different one first, and only the file records that it was made on 2017 March 30, by `WebTorrent <https://webtorrent.io>`. Debian's two web seeds reach a magnet user only as `ws`, which Deluge and aria2 ignore and Transmission 4.1 drops. And a hash names one exact version of the files: the Internet Archive regenerates an item's torrent whenever the item changes, so an Archive magnet names the item as it was when the link was made.

A link a publisher writes can even disagree with the file beside it. Kiwix publishes both for its offline copies of Wikipedia, and on 2026 December 3 the magnet for the French edition named a different info hash from the .torrent served next to it, so magnet users and .torrent users of the same file were in different swarms.

Publish both, when you can: the magnet for sharing anywhere, and the .torrent for clients that should have everything at once.

## When a magnet doesn't work

- **Stuck at "downloading metadata."** See "When a magnet never finishes." The most common fix is a tracker that answers.
- **The wrong program opens, or nothing does.** Change the default handler as described in "From the click to the client." A Chrome user on Windows with a link over 2,046 characters needs Chrome 141 or later.
- **The hash changed when you copied it.** Base32 and hex, v1 and v2, and BiglyBT's truncated v2 hash all name the same torrent. See "What you get when you copy one."
- **The name is different.** `dn` is only a placeholder until the metadata's name replaces it, and qBittorrent writes your rename into the links you copy.
- **The trackers are gone.** The usual causes are `&amp;` in a pasted link, a `+` in a tracker's address, WebSocket trackers in libtorrent 2.0, and tiers flattened on copy.
- **A v2 magnet is refused.** Only libtorrent 2.x clients and BiglyBT accept a link with only a `btmh`. A hybrid link with both hashes works everywhere.
- **It doesn't work in a browser.** Browser clients need WebRTC peers, reached through WebSocket trackers, and have no DHT. The link needs a `wss://` tracker that browser peers use.

## The history of magnet links

A magnet link's form was settled by one person in one week of 2002, for a different peer-to-peer network, and its specification was revised once. Everything BitTorrent users rely on beyond the hash and the name came afterward, from mailing lists, forum threads, and the code of clients that needed something and wrote it. What follows is that record, from the links that came before to the second hash BitTorrent added in 2017.

### Before the link

On 2001 April 14, the site of eDonkey2000, the file-sharing network run by MetaMachine, announced a new release under the signature "Swamp":

> It is now possible to create links in HTML that will add servers or start downloads in the donkey.
>
> *"Swamp," [eDonkey2000 release news](https://web.archive.org/web/20010515224757id_/http://edonkey2000.com:80/), 2001 April 14*

An `ed2k://|file|name|size|hash|` link named a file by a hash of its contents, so a web page could point at a file no matter who had it. Freenet had its own `freenet:` keys, and other networks invented schemes as they went, each one tied to its own program.

At Bitzi, a small company that ran a public catalog of files identified by their hashes, [Gordon Mohr](http://xavvy.com/) was working on the same idea from the other side. Mohr founded Bitzi in 2001, served as its chief technology officer, and signs his mail and his accounts "[gojomo](https://github.com/gojomo)." Bitzi's "bitprint" combined a SHA-1 hash with a Tiger tree hash, a hash of hashes that can verify a file piece by piece, and Mohr wanted every network to name files that way. In October 2001 he proposed HUGE, the Hash/URN Gnutella Extensions, to the Gnutella Developer Forum:

> HUGE is a collection of incremental extensions to the Gnutella protocol (v 0.4) which allow files to be identified and located by Uniform Resource Names (URNs) -- reliable, persistent, location-independent names, such as those provided by secure hash values.
>
> *Gordon Mohr, [Hash/URN Gnutella Extensions (HUGE) v0.94](https://rfc-gnutella.sourceforge.net/src/draft-gdf-huge-0_94.txt), Gnutella Developer Forum, 2002 April 30*

HUGE wrote a file's SHA-1 as `urn:sha1:` followed by 32 characters of base32, and fetched files by those names using a convention from Justin Chapweske's "HTTP Extensions for a Content-Addressable Web," posted to the p2p-hackers list on 2001 October 7, while he ran Onion Networks and before he founded Swarmcast, a company built on downloading one stream from many sources. Among HUGE's goals was "cross-indexing GnutellaNet content against external catalogs (e.g. Bitzi) or foreign P2P systems." By April 2002 it reported that "a number of commercial and non-commercial clients have expressed support for and substantially implemented this specification's sections." Mohr would later call HUGE "Magnet-URI's immediate predecessor."

### One week in June 2002

Mohr registered the magnet-uri project on SourceForge on 2002 May 28, wrote "MAGNET v0.1" on June 12, opened a mailing list for it on June 13, and revised the specification on June 17. That was its last revision. The specification and the project page are still online, unchanged, and the page still says "Last revised, June 17, 2002 -- many changes still possible." On June 18 he announced it on p2p-hackers:

> In a way, "magnet:" URIs could be thought of as project- and vendor-
> neutral versions of the P2P-system-specific URIs that have been
> proliferating. (Examples include "ed2k", "freenet", "mnet", "sig2dat",
> and probably others.) However, "magnet" URIs are more general and
> fuzzy in meaning -- a "magnet:" URI will bring up a list of locally
> available options, instead of telling a single program, which
> monopolizes the "magnet:" type, an exact action to take.
>
> *Gordon Mohr, ["Comments sought: MAGNET-URI scheme"](https://web.archive.org/web/20030515012455id_/http://zgp.org:80/pipermail/p2p-hackers/2002-June/000622.html), p2p-hackers, 2002 June 18*

The [specification](https://magnet-uri.sourceforge.net/magnet-draft-overview.txt) defined four parameters, `xt` for an exact topic, `dn` for a display name, `kt` for a keyword search, and `mt` for a manifest, a link to a list of other links. It allowed numbered repeats like `xt.1` and `xt.2`, reserved the prefix `x.` for experiments, and left "a "fallback-location" for content that can't be found via P2P" and "other topic qualifiers ("length")" for later: "These remain to be designed; comments wanted." On the name it said:

> MAGNET is not really an acronym for anything -- simply a name
> chosen to conjure up nice imagery of client-side apps connecting
> themselves, magnet-like, to websites where they can offer extra
> features, and of things that people want being pulled towards
> them. (Perhaps there can be a contest to make up an after-the-fact
> acronym for it.)
>
> *Gordon Mohr, [MAGNET v0.1](https://magnet-uri.sourceforge.net/magnet-draft-overview.txt), 2002 June 17*

The machinery behind the links was the part that never caught on. Each local program interested in magnets was to run a small web server on the lowest free port from 45100 to 45199, and a magnet click would open a page whose script asked each of those servers what it could offer, so that no program had to own the scheme. The project page promised that "Programs need not fight over installing themselves as *the* one "magnet:" handler -- instead, "magnet:" always brings up a list of options." Mohr wrote in 2012, "I don't know if any code other than my demo ever implemented that localhost-handler trick." Programs registered themselves as the one handler instead, and within two years the project's own list of tools included MagnetHandler, a Windows program whose job was to show users which of their programs could open a link. The page's wording softened from "always brings up a list of options" to "can bring up a list of options, for the user to choose from."

Six days after the announcement, BitTorrent's author was in the same thread. Bram Cohen had released BitTorrent the year before and was trying to make his program open its own links from a browser:

> Do you know where there's documentation for that? I've spent considerable
> time searching for any documentation at all, and other than the old way of
> doing it with netscape 3 I haven't found anything.
>
> I think the keys I'm currently putting in the registry *should* work, but
> somehow they don't. They work with IE though.
>
> *[Bram Cohen](https://en.wikipedia.org/wiki/Bram_Cohen), [p2p-hackers](https://web.archive.org/web/20020830045429id_/http://zgp.org:80/pipermail/p2p-hackers/2002-June/000626.html), 2002 June 24*

Mohr pointed him to Microsoft's documentation and to the registry keys eDonkey2000 used for `ed2k:` links. BitTorrent went on with .torrent files, and magnet links would reach it years later, from another direction. Cohen founded BitTorrent, Inc. in 2004, and in 2017 Chia Network, where he is chief technology officer.

Mohr also argued, that July, that a scheme like this needed no registry: "You don't even really need a formal IANA-type registration procedure when your universe of possibilities is small, and all people who might be choosing conflicting tokens can easily find each other." Search engines and the Internet Archive, he suggested, let a name be claimed "by widespread use." Nobody registered `magnet` for ten years.

### Spreading without a specification, 2002 to 2004

Shareaza, a Gnutella client for Windows written by Michael Stokes, supported magnet links by 2002 July 4, when Tor Klingberg posted "Shareaza has magnet support" to the new mailing list. Its site claimed the first place:

> Shareaza was the first client to introduce true web-linking to the Gnutella network, making it easy to place links to shared files on web pages and other dynamic media.
>
> *[Shareaza](https://en.wikipedia.org/wiki/Shareaza), ["P2P Web-Linking with Shareaza"](https://web.archive.org/web/20020806184412id_/http://www.shareaza.com:80/news/magnet.aspx), captured 2002 August 6*

Stokes opened Shareaza's source in 2004 and went on to co-found Mercora, a peer-to-peer radio service. The others followed, each dated by its own record:

- **gtk-gnutella** learned to read magnets typed into its search box in version 0.91.1, released 2002 November 22, from a patch by David Belius that maintainer [Raphael Manfredi](https://github.com/rmanfredi) logged on November 17. Manfredi still leads gtk-gnutella, which released version 1.3.2 in October 2026.
- **BearShare** put up a magnet page by February 2003 whose key sentence matches Shareaza's word for word but for the product's name: "supports P2P standard magnet: URIs, along with network specific gnutella:// URIs, and several more just in case."
- **LimeWire** shipped magnet support in 2.9.7 in March 2003, announced to the list by [Greg Bildson](https://github.com/gbildson), Lime Wire's chief technology officer. Its sample page offered Shakespeare plays and US Supreme Court decisions as magnets, with a warning: "Please note that Magnet links currently only work on Windows platform using IE browser."
- **MLDonkey** added "Support for Magnets and HUGE" to its Gnutella plugin on 2003 April 1.
- **DC++**, [Jacek Sieka](https://github.com/arnetheduck)'s client for the Direct Connect network, added Tiger tree hashing in version 0.307 (2004 March 10) and magnet links in 0.4032 (2004 August 8), with MagnetHandler bundled in its installer. Sieka now co-leads Nimbus, an Ethereum client, at Status.

Kazaa came last in this period. Sharman Networks, a company incorporated in Vanuatu and run from Sydney, had bought Kazaa in January 2002, and its Kazaa Media Desktop 2.6 added magnet links late in 2003, with Kazaa's own hash, `urn:kzhash:`. Sharman's director of technology, [Phil Morle](https://en.wikipedia.org/wiki/Phil_Morle), joined the mailing list to show Mohr Kazaa's new playlist format, and co-maintained MagnetHandler. Kazaa's help pages sold the links to publishers in terms that read today like the argument for every swarm since:

> Previous to magnet links, content owners would have to host all downloadable files and pay the fees for all bandwidth occurred when users download them. If a particular file or set of files proved popular, the owner’s bandwidth bill would rise proportionally. Magnet links solve this issue by allowing the content owners to move their distribution method for media files to the much-more economical p2p model.
>
> *Sharman Networks, [Kazaa Magnet Links guide](https://web.archive.org/web/20031206180121id_/http://www.kazaa.com:80/us/help/guide_magnet_links.htm), captured 2003 December 6*

The link Kazaa published for its own developer kit carried two exact topics, its `kzhash` and a Gnutella `urn:sha1`: the cross-network link Mohr's specification imagined, issued by a network other than Gnutella. Morle went on to co-found the Sydney incubator Pollenizer, and is a partner at Main Sequence, the venture firm founded by Australia's national science agency.

Along the way the users of the scheme added what the specification had left open. A July 2002 post by Mohr on the mailing list, titled `Idea for handling "start" or "fallback" URIs in magnet links`, became the practice he described a year later:

> There's a facility in the "magnet:" URI format, as practiced, for
> other URIs to be referenced as "exact substitutes" or "acceptable
> substitutes" of the main "topic" of the "magnet:" link.
>
> *Gordon Mohr, [p2p-hackers](https://web.archive.org/web/20030926133336id_/http://zgp.org:80/pipermail/p2p-hackers/2003-July/001283.html), 2003 July 15*

Those are `xs` and `as`. Later wikis expanded them as "exact source" and "acceptable source," gtk-gnutella's changelog called `as` an "Alternate Source," and today's clients still disagree about what `as` points to. `xl`, the exact length, has no surviving origin at all. The mailing list where these were settled had 32 members in October 2002 and kept its archives for members only. When Yahoo closed its groups, the messages went with it, and only subject lines survive in a handful of archived index pages, so the design record of a scheme built to name things by their content survives by the accident of where it was stored.

The project page's list of "Software that handles MAGNET URIs" tells the period in order: Shareaza alone in November 2002, then BearShare and Xolox, LimeWire, TrustyFiles and Kazaa Media Desktop by the end of 2003, and Phex by 2005. No BitTorrent client ever appears on it. The page hasn't changed since.

### BitTorrent takes it up, 2004 to 2008

BitTorrent's version began with the mechanism, before the link. On 2004 June 13, Arvid Norberg, who still maintains libtorrent today, added "a metadata extension. i.e. torrent-less downloads" to libtorrent, his BitTorrent library:

> The point with this extension is that you don't have to distribute the metadata (.torrent-file) separately. The metadata can be distributed through the bittorrent swarm. The only thing you need to download such a torrent is the tracker url and the info-hash of the torrent.
>
> *[Arvid Norberg](https://github.com/arvidn), [libtorrent manual](https://web.archive.org/web/20061222205912id_/http://www.rasterbar.com/products/libtorrent/manual.html), as captured 2006 December 22*

libtorrent's extension protocol of the time was, in Norberg's words, "based on a protocol designed by Nolar, one of the developers of Azureus. Azureus never ended up using it though."

The first BitTorrent magnet links came from Azureus, the Java client later renamed Vuze. Azureus 2.3.0.0, released 2005 May 2, shipped a distributed database of its own and, in its changelog's words, "Magnet URI for location of decentralised torrents." Its links were `magnet:?xt=urn:btih:` followed by the info hash in base32, the encoding the magnet scheme already used for `urn:sha1`. They resolved through Azureus's own DHT, so they worked among Azureus users, and the Azureus wiki warned that they were "only guaranteed to work on decentralised torrents." No record says who chose the name `btih`.

The design that lasted came from two other clients. By September 2006 Norberg and [Ludvig Strigeus](https://en.wikipedia.org/wiki/Ludvig_Strigeus), the author of µTorrent, had replaced libtorrent's extension protocol with one that names each extension in the handshake, and the text that became its specification explains that "the names of the extension messages requires unique names, which is much easier to do without a global registry." µTorrent 1.8's first alpha shipped "Metadata extension" on 2007 November 13. libtorrent added `ut_metadata` on December 2 and magnet link functions on December 3, and on December 21 Norberg committed drafts of both extensions to bittorrent.org, where they became [BEP 9](https://www.bittorrent.org/beps/bep_0009.html) and [BEP 10](https://www.bittorrent.org/beps/bep_0010.html). BEP 9's opening paragraph is unchanged since the draft:

> The purpose of this extension is to allow clients to join a swarm and complete a download without the need of downloading a .torrent file first. This extension instead allows clients to download the metadata from peers. It makes it possible to support *magnet links*, a link on a web page only containing enough information to join the swarm (the info hash).
>
> *Greg Hazel and Arvid Norberg, [BEP 9](https://www.bittorrent.org/beps/bep_0009.html)*

The draft said the info hash was "encoded as base32." On 2008 May 6 [Greg Hazel](https://github.com/ghazel) of BitTorrent, Inc. changed it to 40 hexadecimal digits, keeping base32 "for compatability with existing links in the wild." On the bittorrent.org forum, an Azureus developer who signs as [The 8472](https://github.com/the8472) objected, and Hazel answered with a prediction:

> Well, there's only one thing i dislike about it... it's using the 40byte hex representation, whereas all existing links use base32. I've raised the question before... but why change it? I don't see the necessity.
>
> *The 8472, ["Discussion of BEP 9"](https://web.archive.org/web/20080927063403id_/http://forum.bittorrent.org:80/viewtopic.php?id=15), bittorrent.org forum, 2008 May 22*

> The spec actually says either may be used. My preference would be for a shift to 40byte hex representation, since that is the way the infohash is usually viewed. If supporting clients allow either, there could eventually be a shift.
>
> *Greg Hazel, same thread, 2008 May 27*

µTorrent's own "copy magnet URI" still wrote base32 at the time, pointed out [David Harrison](https://john.cs.olemiss.edu/~harrison/index.html), the founding co-editor of bittorrent.org, who later co-founded Samba TV and now teaches at the University of Mississippi. The 8472 answered, "Apply KISS." On July 9 Harrison closed the exchange: "Greg wants to keep the 40-byte hex. I am booting this up to Bram to consider." No ruling is on record. Hex stayed in the specification, and µTorrent 1.8 went stable on 2008 August 9 with magnet links among its "major features." Hazel went on to help design uTP, BitTorrent's transport that yields to other traffic, to co-author the IETF's LEDBAT standard, RFC 6817, and to co-found Open Garden, whose FireChat app passed messages from phone to phone.

### The shift, 2009 to 2012

Hazel's shift came from the index sites. On 2009 November 17, The Pirate Bay shut down its tracker and put a magnet link on every torrent's page, in hex, explaining its reasoning in technical terms:

> With decentralized peer acquisition, there is no central tracker that can be down.
> With decentralized fetching of metadata (torrents) we don't need to rely on a single server that stores and distributes torrent files.
>
> *The Pirate Bay, ["Worlds most resiliant tracking"](https://web.archive.org/web/20100331225233id_/http://thepiratebay.org/blog/175), 2009 November 17*

The post anticipated the hex question, telling readers whose clients failed to upgrade them. Two days later Vuze 4.3.0.2 shipped "Parse hex-encoded magnet URIs too [The 8472]," written by the developer who had argued for base32 eighteen months before. Twelve days after the announcement, [Juliusz Chroboczek](https://www.irif.fr/~jch/), who also wrote the DHT library Transmission uses, opened a Transmission ticket at 16:40 UTC:

> For magnet links, we should grok the ws= parameter, which specifies a webseed:
>
> *Juliusz Chroboczek, [Transmission ticket #2631](https://web.archive.org/web/20151001003208id_/https://trac.transmissionbt.com/ticket/2631), 2009 November 29*

[Charles Kerr](https://github.com/ckerr), who still leads Transmission, committed it at 17:49, and Transmission 1.80 added magnet links on 2010 January 20. In the same ticket Kerr declined to read `as` as a web seed: "It's not clear to me that as= couldn't be a link to the metadata instead of the data." The forum post that first proposed `ws` was never archived, and no BEP defines it.

TorrentFreak reported a year later that nearly every large index had added magnet links. On 2012 January 12, The Pirate Bay made the magnet its default download link, saying that "it saves us a huge amount of bandwidth," and at the end of February it stopped offering .torrent files at all. The difference in size was the argument: a 2009 archive of the site's torrent files was 21.3 GB, and a 2012 file of its magnet links, for nearly twice as many torrents, was 90 MB. In a Hacker News thread about the January announcement, Mohr wrote:

> Hey! I invented the magnet link, almost 10 years ago.
>
> Great to see it still evolving and spreading, based simply on its loosey-goosey merits.
>
> *Gordon Mohr, [Hacker News](https://news.ycombinator.com/item?id=3458655), 2012 January 13*

Vuze, whose predecessor had shipped the first BitTorrent magnet links, was late to resolve them the BEP 9 way. From 2009 it fell back on a central lookup service, `magnet.vuze.com`, after 20 seconds, and it fetched metadata from peers natively only in 4.7.1.0, in July 2012, with code [Paul Gardner](https://github.com/parg) had written that March. Gardner leads its successor, BiglyBT, today.

### Standards catch up, 2012

The browser makers admitted the scheme that year on an anonymous request. On 2012 May 31, someone used the WHATWG's feedback form to ask that `magnet` be added to the short list of schemes a web page may register a handler for:

> Consider adding the 'magnet' scheme to the whitelisted schemes for torrent
> clients which possess a web interface (Such as Deluge or Transmission)
>
> *Anonymous, [W3C Bug 17261](https://www.w3.org/Bugs/Public/show_bug.cgi?id=17261), 2012 May 31*

[Ian Hickson](https://en.wikipedia.org/wiki/Ian_Hickson), the HTML specification's editor, added it on August 28 with the commit message "Whitelist another scheme." A month later, on 2012 September 23, [Dave Thaler](https://datatracker.ietf.org/person/Dave%20Thaler), then at Microsoft, registered `magnet` with IANA as a provisional scheme, one of 67 schemes he filed in the registry. Its [template](https://www.iana.org/assignments/uri-schemes/prov/magnet) still describes the Gnutella form, `magnet:?xt=urn:sha1:<hash of file>&dn=<display name>`, names "Magnet-URI Project" as its creator, and answers every question about encoding, interoperability, and security the same way: "Unknown, use with care." It is still provisional.

libtorrent's own links switched from base32 to hex in 2013, and shipped that way in 1.0 the next year.

### The second hash, 2016 to 2021

In 2013 [Feross Aboukhadijeh](https://feross.org/), who now runs the software security company Socket and teaches web security at Stanford, started WebTorrent, a BitTorrent client that runs in a web page, and wrote its `magnet-uri` module that October. It carried `ws`, `xs`, and WebSocket trackers into the browser, and in 2015 it settled the `as` question the other way from Transmission: "The "ws" key is an alias for "as". They both point to web seed sources."

On 2016 May 16 The 8472 added a peer address to BEP 9, "I have seen people struggle on IRC with directly exchanging files without a tracker. This might help in some cases," and renamed it from `peer` to `x.pe` within hours "to conform to" Mohr's draft of 2002. BEP 9 explains why it didn't use `xs`: "Since no URI scheme identifier has been allocated for bittorrent ``xs=`` is not used for this purpose." Two months later [Luca Matteis](https://github.com/lmatteis)'s BEP 46 used `xs=urn:btpk:` anyway, for torrents that update through the DHT.

On 2017 February 23 Google announced the first SHA-1 collision. Three days later The 8472, who now serves on the Rust programming language's library and compiler teams, opened the draft of BitTorrent v2, which moved pieces and info hashes to SHA-256 and listed "btmh magnets using multihash format instead of btih" and "hybrid torrents as upgrade path" among its changes. By then magnets could be taken for granted. [Steven Siloti](https://github.com/ssiloti), the BEP editor, who would go on to write most of libtorrent's v2 support, reviewing the draft:

> BEP 9 is already a de facto requirement due to the prevalence of magnet links so it doesn't seem like that much of a burden to depend on it.
>
> *Steven Siloti, [review of the BitTorrent v2 draft](https://github.com/bittorrent/bittorrent.org/pull/59), 2017 March 22*

That May a proposal from [dessalines](https://github.com/dessalines), who later co-created the federated link aggregator Lemmy, to select files from a magnet link, which became [BEP 53](https://www.bittorrent.org/beps/bep_0053.html), drew the sharpest disagreement in the magnet record about what the protocol is for. Siloti saw a use for "a "deep link" to a specific file in a torrent." The 8472 answered, "The bittorrent protocol was and is only designed to transfer the whole content. Selective downloading is something clients hacked on later." BEP 53 was merged as a draft in June 2017 and is still one.

libtorrent 2.0 brought v2 torrents and `btmh` links to qBittorrent in September 2020. On 2021 November 17, BiglyBT, the successor to Vuze, switched its generated links from base32 to hex, thirteen years after The 8472 argued the other side on the bittorrent.org forum.

### What lasted

The magnet link that names a BitTorrent swarm today is Mohr's syntax wrapped around Azureus's `btih`, resolved by µTorrent's and libtorrent's metadata extension, in the hex Greg Hazel chose, carrying a `ws` that came from a forum post nobody saved and an `x.pe` named to honor a draft revised once in 2002. Mohr's own account, in the same 2012 thread:

> I don't know if any code other than my demo ever implemented that localhost-handler trick. But the main idea – of a generically-named URI that was descriptive rather than location-centric – had its own legs. It spread from software to software, even without any formal spec stewardship/revisions. A key step for its longevity, when 'magnet' was adopted to wrap the 'btih' identifiers for DHT-based torrent tracking, happened long after my attention moved elsewhere.
>
> *Gordon Mohr, [Hacker News](https://news.ycombinator.com/item?id=3459959), 2012 January 13*

Mohr went on to lead the Internet Archive's web archiving projects, including its Heritrix crawler and the WARC file format, and later advised the original creators of Zcash. Bitzi closed on 2013 December 31. In 2002 he had argued that a name could be claimed by widespread use. The scheme he named is still provisional at IANA, its specification still says "many changes still possible," and the link it describes opens in every major BitTorrent client.

## References

1. Mohr, G. *MAGNET v0.1.* Created 2002 June 12, revised 2002 June 17. https://magnet-uri.sourceforge.net/magnet-draft-overview.txt
2. Mohr, G. *Comments sought: MAGNET-URI scheme.* p2p-hackers, 2002 June 18. https://web.archive.org/web/20030515012455id_/http://zgp.org:80/pipermail/p2p-hackers/2002-June/000622.html
3. Mohr, G. *Hash/URN Gnutella Extensions (HUGE) v0.94.* Gnutella Developer Forum, 2002 April 30. https://rfc-gnutella.sourceforge.net/src/draft-gdf-huge-0_94.txt
4. Chapweske, J. *HTTP Extensions for a Content-Addressable Web.* p2p-hackers, 2001 October 7; W3C www-talk, 2001 November 29. https://lists.w3.org/Archives/Public/www-talk/2001NovDec/0090.html
5. MAGNET-URI Project. *Project home page,* captured 2002 November 27 and 2003 December 27. https://magnet-uri.sourceforge.net/
6. eDonkey2000. *New Release :: 4.14.01.* 2001 April 14, archived copy. https://web.archive.org/web/20010515224757id_/http://edonkey2000.com:80/
7. Cohen, B. Reply in "Comments sought: MAGNET-URI scheme." p2p-hackers, 2002 June 24. https://web.archive.org/web/20020830045429id_/http://zgp.org:80/pipermail/p2p-hackers/2002-June/000626.html
8. Shareaza. *P2P Web-Linking with Shareaza.* Captured 2002 August 6. https://web.archive.org/web/20020806184412id_/http://www.shareaza.com:80/news/magnet.aspx
9. Lime Wire LLC. *Magnet sample page.* Captured 2003 October 2. https://web.archive.org/web/20031002234527id_/http://www.limewire.com:80/english/content/magnet.shtml
10. Sharman Networks. *Kazaa Magnet Links guide.* Captured 2003 December 6. https://web.archive.org/web/20031206180121id_/http://www.kazaa.com:80/us/help/guide_magnet_links.htm
11. Mohr, G. On "exact substitutes" and "acceptable substitutes." p2p-hackers, 2003 July 15. https://web.archive.org/web/20030926133336id_/http://zgp.org:80/pipermail/p2p-hackers/2003-July/001283.html
12. gtk-gnutella. *ChangeLog.* https://github.com/gtk-gnutella/gtk-gnutella/blob/devel/ChangeLog
13. DC++. *Changelog.* https://dcplusplus.sourceforge.io/webhelp/changelog.html
14. Norberg, A. *libtorrent manual* and *extension protocol,* Rasterbar Software, archived 2005 December 26 and 2006 December 22. https://web.archive.org/web/20061222205912id_/http://www.rasterbar.com/products/libtorrent/manual.html
15. Azureus. *Changelog,* release 2.3.0.0, 2005 May 2, archived copy. https://web.archive.org/web/20050507094110id_/http://azureus.sourceforge.net:80/changelog.php
16. Azureus wiki. *Magnet link.* Last modified 2006 May 18, archived copy. https://web.archive.org/web/20060615194752id_/http://www.azureuswiki.com:80/index.php/Magnet_link
17. Hazel, G., and Norberg, A. *Extension for Peers to Send Metadata Files.* BEP 9. https://www.bittorrent.org/beps/bep_0009.html
18. Norberg, A., Strigeus, L., and Hazel, G. *Extension Protocol.* BEP 10. https://www.bittorrent.org/beps/bep_0010.html
19. bittorrent.org. *BEP repository and its history.* https://github.com/bittorrent/bittorrent.org
20. bittorrent.org forum. *Discussion of BEP 9: The Metadata Extension.* 2008 March to July, archived copy. https://web.archive.org/web/20080927063403id_/http://forum.bittorrent.org:80/viewtopic.php?id=15
21. Transmission. *Ticket #2631,* 2009 November 29, archived copy. https://web.archive.org/web/20151001003208id_/https://trac.transmissionbt.com/ticket/2631
22. The Pirate Bay. *Worlds most resiliant tracking.* 2009 November 17, archived copy. https://web.archive.org/web/20100331225233id_/http://thepiratebay.org/blog/175
23. Van der Sar, E. *The Pirate Bay, One Year After The Tracker Shut Down.* TorrentFreak, 2010 November 17. https://torrentfreak.com/the-pirate-bay-one-year-after-the-tracker-shut-down-101117/
24. Mohr, G. Comments on Hacker News, 2012 January 13. https://news.ycombinator.com/item?id=3459959
25. W3C. *Bug 17261: add magnet to the registerProtocolHandler whitelist.* 2012. https://www.w3.org/Bugs/Public/show_bug.cgi?id=17261
26. IANA. *Provisional URI scheme registration: magnet.* 2012 September 23. https://www.iana.org/assignments/uri-schemes/prov/magnet
27. Aboukhadijeh, F., and contributors. *magnet-uri.* https://github.com/webtorrent/magnet-uri
28. bittorrent.org. *Pull request #59: the BitTorrent v2 draft.* 2017. https://github.com/bittorrent/bittorrent.org/pull/59
29. Cohen, B. *The BitTorrent Protocol Specification v2.* BEP 52. https://www.bittorrent.org/beps/bep_0052.html
30. dessalines. *Magnet URI extension: Select specific file indices for download.* BEP 53. https://www.bittorrent.org/beps/bep_0053.html
31. Norberg, A. *BitTorrent v2.* libtorrent blog, 2020 September 7. https://blog.libtorrent.org/2020/09/bittorrent-v2/
