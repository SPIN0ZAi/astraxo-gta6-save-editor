# vendor/poc

From [GarlicTransfer](https://github.com/earthonion/GarlicTransfer) v0.3.7 by earthonion, GPL-3.0.
The Python files follow upstream except for the changes listed here and the longer key waits commented in `dt_pair.py` and `dt_ppr_client.py`. The PS5 protocol itself (discovery answers, handshake, commands, data) is unchanged, except for the choice of the console-info reply described under 0.3.2 (and, also under 0.3.2, a free upload's save is either sent byte for byte as before or not at all).

- `dt_pair.py`: on macOS the pairing listener binds to `0.0.0.0`, because a normal user can bind ports below 1024 only on the wildcard address there.
- `dt_source.py`: when `DT_CONSOLE_IP` is set (the app sets it on macOS only), the source keeps sending its discovery answer to the console without waiting for the console's search broadcast. On Wi-Fi a Mac often receives only part of that broadcast, or none, and the PS5 then does not list the Mac. On macOS the discovery socket is bound without `SO_REUSEADDR`, and the data port opens when the PS5 connects.

Windows (GTA6 Save Editor 0.3.1), so that a helper left over from an earlier run can never share a port with a new one:

- `dt_source.py`, output (`Tee`): the log file (`DT_LOG`) is appended to instead of overwritten, with a header line per run (date, pid, parent pid) and the time on each line; the text sent to the editor is unchanged. When the editor's pipe is gone (the editor ended), the helper writes `[dt] engine pipe closed` to its log and stops at once (exit code 4) instead of failing in whichever thread printed.
- `dt_source.py`, ports: TCP 1004 and 1005 (also the PS5 Pro `[::]:1005` listener) are bound without `SO_REUSEADDR`, so a second listener gets WinError 10048 instead of sharing the port; a connection in TIME_WAIT does not block that bind on Windows. UDP 1006 is bound with `SO_EXCLUSIVEADDRUSE`. Linux keeps `SO_REUSEADDR`; macOS is unchanged.
- `dt_source.py`, discovery: when UDP 1006 cannot be bound, the helper prints `[ddp] UDP 1006 is in use: ...` and stops (exit code 5) instead of holding TCP 1004/1005 without discovery.
- `dt_pair.py`: on Windows the pairing listener binds UDP 1006 with `SO_EXCLUSIVEADDRUSE` and TCP 1004 without `SO_REUSEADDR` (still on the address it advertises).

GTA6 Save Editor 0.3.2, for consoles that send back over IPv6 (reported for a PS5 Pro, a PS5 Slim and one standard PS5):

- `dt_source.py`, the reply to a power request (0x91/0x93) is decided from the request alone (`power_reply_kind`): the extended console info and the IPv6 data listener only when the request has hardware 3 at bytes 44-47 and `01 00 00 00` at bytes 52-55. Every other console gets the original reply byte for byte, including a hardware-3 console that sends `00 00 00 00` there. `DT_PS5_PRO` is no longer read. (Upstream picks the extended reply for every hardware-3 console.)
- `dt_source.py`, keys: every session gets its keys from the oracle, the IPv6 data channel included, as in GarlicTransfer 0.4.6-beta (commit c6607e6). The fixed local key is used only with `--ipv6`.
- `dt_source.py`, output: one line per power request, `[compat] power request 0x91: original reply, data over IPv4` (or `extended reply, data over IPv6`), with no addresses or IDs. When the extended reply is needed but the network adapter has no IPv6 link-local address, `local_link_local` raises `no_ipv6`, and when this PC's network adapters cannot be read at all (`psutil` missing, as in a run from source without `requirements.txt`, or the system refused) `no_adapters`: until 0.9.1 the session then ended without a reply, since 0.9.2 the PS5 is told the IPv4 address (below). `psutil` is now in `requirements.txt`, and `build_mac.sh` hidden-imports it as `build.bat` and `update_app.ps1` do.

GTA6 Save Editor 0.9.2, for PS5s that ask for IPv6: which address of this PC they are told is picked by the helper itself:

- `dt_source.py` (`data_ways`, `pick_way`, `watch_data`, `DATA_WAIT`, `DATA_TRY` and one line in `data_server` are new): such a PS5 can be told this PC's link-local IPv6 address, its global IPv6 address (2000::/3) or its IPv4 address (in the original reply), always of the network adapter it came in on. The first reply names the link-local one, or the one that worked for this PS5 the last time (`DT_DATA_WAY`, set by the editor). A try is over when the PS5 leaves without having opened the data connection, or 20 seconds after the reply (`DT_DATA_WAIT`; twice that for IPv4 and for the way that worked the last time): the helper ends that connection, and the PS5's next start (0x91) gets the next address. When all failed once, it begins again. A data connection keeps the address for the rest of the upload. `[compat]` lines say which way is tried and when a try was ended, with no address in them. Without an IPv6 address for such a PS5, or when this PC's network adapters cannot be read, it is told the IPv4 address (no reply before 0.9.2). A PS5 that does not ask for IPv6 sees no change.
- `dt_source.py`, `refuse_other_console` (0.9.1): a PS5 other than the chosen one is refused before the `[compat]` lines instead of after them.

GTA6 Save Editor 0.3.2, so that an upload the editor lets through without a save held sends only the PS5's own files:

- `dt_source.py`, sending a save (`send_save_chunks`, one added line; `own_files` and `CheckedFile` are new): when `DT_EXPECT_SHA256` is set (JSON, PS5 path to SHA-256; the editor sets it for such an upload only), every file of the save the PS5 asks for is read once and checked against it, and sent from that same copy. When one does not match (it changed after Upload was pressed, or the path is not in the list), nothing of that save is sent: the helper prints `[guard] not sent: <file> (...)` with the file name only, and that data connection ends; the editor stops the upload with error `upload_changed`. Without `DT_EXPECT_SHA256` the files are sent as before, byte for byte.

GTA6 Save Editor 0.3.2, for a PS5 that opens its data port a moment late during a download:

- `dt_backend.py`, download (`open_data_channel` is new; `download()` calls it instead of `DtChannel(host, 1005, ...)`): right after the power-button press the PS5 can still have its data port closed ("Preparing to transfer"), and the PC's connect was refused, so the download failed. A refused connect is now tried again every 0.3 s for up to 15 s, on the same address (on Windows a refused connect itself takes about 2 s, so that is about 7 tries), after GarlicTransfer's `open_data_channel` (commit 05f1483, which waits up to 120 s and also falls back from IPv6 to IPv4). Only the TCP connect is tried again: the PS5 and the key service see the same requests as before, one data connection and one key. Any other error, and the last refusal, end the download as before, with the same error. The wait is logged: `PS5 data port not open yet; trying again for up to 15 s`, then `PS5 data port open after N s (K tries)` or `PS5 data port still closed after N s (K tries); giving up`.
- `dt_download.py`, `DtChannel`: an optional `sock`, a connection to the port that the caller made already (`open_data_channel`); without it the channel connects by itself as before.

GTA6 Save Editor 1.2.7, Windows' ICMP answer during the PS5 search:

- `dt_discovery.py`, `discover_routes`: on Windows a search sent to an address with nothing on UDP 1006 comes back as an ICMP "port unreachable", which the next read on that socket raises as WinError 10054 (`ConnectionResetError`). The search then ended with a Python error (the editor's `tool_failed`) instead of the PS5s found or none. Such an error now ends the reads of that socket for the moment, as `BlockingIOError` does; the search goes on until its time is up (as Save Garage 1.43.5 by NotHGM). The SRCH sent and the answers read are unchanged.

 The `local_worker` folder (helper payload for jailbroken consoles) is not included because this project does not use it.

These files implement the PS5 Data Transfer protocol: discovery, pairing, download and upload.
