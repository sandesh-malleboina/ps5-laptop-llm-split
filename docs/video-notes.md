# Notes on "I ran Qwen 3.8 27B on PS5 (and It's Fast!)"

- Video: https://www.youtube.com/watch?v=9efQr3ljWQk (Red Stapler, uploaded 2026-10-20, 8:07)
- Notes made 2026-12-25 from the full caption track (saved in `video/transcript.txt`).
- Limit: YouTube refused the video file itself (HTTP 403), so I could not read the commands shown on screen. Where the video says "here are my flags", the commands below are rebuilt from llama.cpp's own documentation and marked as such.

## 1. What the video does, step by step

| Time | What he does |
|---|---|
| 0:00 | Result first: Qwen3.8-27B in a 3-bit quant runs on the PS5 alone at 16 tokens/s. With the PS5 linked to a PC by RPC he runs the "177B" Qwen3.8-Flash-Next at 10 tokens/s. |
| 0:52 | Method 1, a native PS5 app (PS5LM+): easy, but still under the PS5 system, about 12 GB usable, and the system kills it before a 9 GB model with a useful context loads. |
| 1:37 | Method 2, boot Linux and skip the PS5 system: about 14 GB usable as GPU memory. |
| 2:07 | Distro: Ubuntu (about 1.2 GB idle), Debian 12 (about 0.8 GB), or no desktop at all (about 0.7 GB). |
| 2:31 | Flash the image to a USB drive, ideally an M.2 SSD in a USB enclosure. Use a rear port or the front USB-C port; the front USB-A port is slow. |
| 3:00 | Run the Linux loader payload. The console goes to rest mode; wait until the orange light stops blinking, then press power. Finish the Ubuntu first-boot setup with a keyboard and mouse. |
| 3:31 | Wi-Fi: Marvell chips work, MediaTek chips need a USB Wi-Fi dongle (he says). Follow the loader's GitHub page: stop automatic kernel updates, set up fan control. |
| 3:53 | Install build tools (CMake, Vulkan tools, Git), clone llama.cpp, build it with the Vulkan option on. |
| 4:15 | Download Qwen3.8-27B in an IQ3_XXS quant made with the "GSQ-RCO" method. |
| 4:35 | Raise the TTM page limit in the boot parameters so the GPU may use nearly all memory: 15.5 GB x 1024 x 1024 / 4 = 4,063,232 pages. Power off fully, boot again. |
| 5:00 | Start `llama-server`, point an AI client at the PS5's IP address. Result: 16 tokens/s generation, about 200 tokens/s for reading the prompt. |
| 5:51 | With the desktop running about 60k tokens of context fit; without the desktop 70k to 80k. |
| 6:06 | RPC: direct Ethernet cable PS5 to PC with fixed IP addresses, rebuild llama.cpp with the RPC option, start the RPC server on the PS5, add `--rpc <PS5 address>:<port>` on the PC, and use the tensor-split option ("TS flag") to decide how much goes to the PS5. |
| 6:50 | Qwen3.8-Flash-Next at 4-bit and 80k context: about 15 GB on an RTX 5060 Ti, 7 GB on an RTX 4060, 7 GB on the PS5. 40 to 50 tokens/s prompt reading, 10 tokens/s generation. |
| 7:23 | Problems to expect: the Marvell Wi-Fi is unstable under load (use a cable or USB Wi-Fi); cheap USB enclosures drop out under load (install Linux on an M.2 SSD inside the PS5 instead). |

## 2. Every claim, checked

"Here" means this PS5 and this laptop.

| Claim in the video | Verdict | What I checked |
|---|---|---|
| Linux loader supports firmware up to 13.60 | Confirmed | `~/ps5-linux/ps5-linux-loader/README.md`: firmwares 3.00 to 13.60, Phat, Slim and Pro. |
| Front USB-A port is slow; use rear ports or front USB-C | Confirmed | Same README: the front top USB-A port is USB 2.0. |
| Payload puts the console in rest mode; wait for the orange light to stop blinking, then press power | Confirmed | Same README, same wording. |
| MediaTek Wi-Fi has no Linux driver, needs a dongle | Outdated | The README now says Marvell (Phat/Slim) and MediaTek MT7925 (Pro) both work. This PS5 has the Marvell chip and its Wi-Fi works. |
| Hold kernel packages, use the fan tool | Confirmed for Ubuntu, different here | The README lists the `apt-mark hold` line and `ps5_control`. This PS5 runs Bazzite: kernel updates go through `~/ps5-linux/update-ps5-kernel.sh`, and the kernel manages the fan itself. |
| Linux gives "almost 14 GB of VRAM" | Half confirmed | Here Linux sees 14,435 MiB of memory in total. Out of the box the GPU may use only 7,217 MiB plus 512 MiB (measured), so the limit really must be raised. How much is left for a model depends on what else runs. |
| Raise the TTM page limit in the boot parameters; 15.5 GB = 4,063,232 pages | Confirmed, with two improvements | The arithmetic is right and the file is `cmdline.txt` on the FAT partition (`/boot/efi/cmdline.txt` here; it has no such setting yet, current limit 1,847,778 pages). Improvements: (1) the limit is also a root-writable file, `/sys/module/ttm/parameters/pages_limit`, and BC-250 guides change it without a reboot (not yet tried here); (2) 15.5 GB is more than this PS5 has, so it just means "no limit" and the system can run out of memory. I would use about 13 GB (3,407,872 pages) with no desktop, less with the desktop. |
| Build llama.cpp yourself with Vulkan, later again with RPC | Works, but unnecessary now | llama.cpp's nightly build b13704 (2026-12-24) ships ready-made Linux and Windows Vulkan builds that already contain the RPC server. I unpacked the Linux one on this PS5 and the Windows one on the laptop; the laptop build lists the RX 5600M. The Vulkan build is not yet run on the PS5 (blocked until restart). |
| Qwen3.8-27B exists, is good at coding, has a big context | Confirmed | Official card (Qwen/Qwen3.8-27B, Apache 2.0): 27B dense, 262,144 tokens native context. Vendor-reported scores: Terminal-Bench 2.1 73.0 (Qwen3.6-27B: 63.4), SWE-bench Pro 61.7 (53.5). |
| His quant: IQ3_XXS "GSQ-RCO" | Exists; quality claims disputed | GSQ-RCO is a quantization method from another group. Unsloth says its own quants do as well or better and that the GSQ-RCO comparison was run with too few trials. I did not test either. Unsloth's `UD-IQ3_XXS` is 10.93 GB. |
| 16 tokens/s generation, about 200 tokens/s prompt reading on the PS5 | Not tested here yet | The PS5's graphics stack is stuck until Linux is restarted. A press report gives about 20 tokens/s for the same model on a PS5 Slim with the native app, which is in the same range. |
| 60k context with desktop, 70k to 80k without | Plausible, not tested | Only 16 of the model's 64 layers use ordinary attention (official card), so the per-token memory is about a quarter of a normal model's. |
| PS5LM+ native app, about 12 GB, system kills large loads | App confirmed, limits not checked | PS5LM (Mert Cobanov) and a faster fork are real and run llama.cpp through Vulkan under the PS5 system. I did not verify the 12 GB figure. |
| RPC: direct cable, fixed addresses, `--rpc`, tensor split | Confirmed against llama.cpp's RPC README | Build option `-DGGML_RPC=ON`, option `--rpc host:port`, `--tensor-split` to set shares. Two things the video leaves out: the server binary is now called `ggml-rpc-server` and listens only on 127.0.0.1 unless told otherwise, and llama.cpp itself calls RPC "proof-of-concept, fragile and insecure", so it must only listen on the private cable. |
| "177B" Qwen3.8-Flash-Next at 4-bit on two budget GPUs plus a PS5 | Misleading | Officially it is a 125B model plus a 51B lookup table, with about 6B parameters used per token. A 4-bit file is about 85 GB, and the video shows only 29 GB on GPUs, so the rest sat in the PC's main memory or on its SSD. He does not say how much RAM that PC has. One user reports 4-bit does not fit in 96 GB of RAM. It is out of reach for this PS5 plus this laptop (about 35 GB of memory in total). |
| Marvell Wi-Fi unstable under load, prefer a cable | Consistent with what we saw | This PS5's Wi-Fi was already too weak for VR. The two machines here talk over the gigabit cable. |
| USB enclosures can drop out; M.2 inside the PS5 is the fix | Confirmed as an option | The README has an M.2 section. A USB stick with the small boot partition is still needed to start. |

## 3. What I would do differently from the video, for this setup

1. **No compiling.** Use the ready-made llama.cpp builds (already unpacked in `tools/llama-vulkan` and `tools/llama-cpu` here, and in `C:\ProgramData\ps5link\llama` on the laptop).
2. **Swap the roles.** In the video the PC is the main machine and the PS5 lends 7 GB. Here the PS5 has more usable GPU memory (up to about 13 GB) and the free disk (168 GB), and the laptop has only 5.3 GB of free video memory and 23 GB of disk. So the PS5 runs the server and holds the model files; the laptop is the RPC worker.
3. **Do not set the memory limit above what exists.** Start at about 13 GB without a desktop, and try the runtime file before editing `cmdline.txt`.
4. **Run without the desktop while serving.** This Bazzite desktop is heavier than his Ubuntu; every GB it uses is a GB less for model and context.
5. **Use the built-in multi-token prediction** of Qwen3.8 (`--spec-type draft-mtp --spec-draft-n-max 2`, from the Unsloth guide; about 1.2 to 1.3 times faster on their machines). The video does not mention it. Not yet tried here.
6. **Use the laptop to go from 3-bit to 4-bit**, not to chase a far bigger model. For code, 4-bit is the usual floor; 3-bit loses accuracy. See `plan.md`.
7. **Consider Qwen4-35B-A3B** (released 2026-12-03, after the video). See `plan.md`.

## 4. Commands (rebuilt from documentation, not copied from the video)

PS5, after a restart of Linux:

```bash
# let the GPU use up to 13 GiB for this boot (13*1024*1024/4 pages)
echo 3407872 | sudo tee /sys/module/ttm/parameters/pages_limit
# permanent alternative: add  ttm.pages_limit=3407872  to the single line in /boot/efi/cmdline.txt

cd ~/local-ai/tools/llama-vulkan
LD_LIBRARY_PATH=. ./llama-server -m ~/local-ai/models/Qwen3.8-27B-UD-IQ3_XXS.gguf \
  -ngl 99 -c 60000 --host 169.254.1.1 --port 8080 \
  --spec-type draft-mtp --spec-draft-n-max 2
```

With the laptop as a worker (laptop first, then PS5):

```bash
# laptop (run from here over SSH)
C:\ProgramData\ps5link\llama\ggml-rpc-server.exe --host 169.254.1.2 --port 50052 --device Vulkan0 -c
# PS5: same llama-server line plus
  --rpc 169.254.1.2:50052        # and --tensor-split to set the shares
```

## Sources

- Transcript of the video: `video/transcript.txt`
- ps5-linux loader README: `~/ps5-linux/ps5-linux-loader/README.md`
- [llama.cpp RPC README](https://github.com/ggml-org/llama.cpp/blob/master/tools/rpc/README.md) and [nightly builds](https://github.com/ggml-org/llama.cpp/releases)
- [Qwen/Qwen3.8-27B model card](https://huggingface.co/Qwen/Qwen3.8-27B), [Unsloth Qwen3.8 guide](https://unsloth.ai/docs/models/qwen3.8), [Unsloth GGUF files](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF)
- [Qwen3.8-Flash-Next README](https://raw.githubusercontent.com/QwenLM/Qwen3.8-Flash-Next/main/README.md) and [its Hugging Face discussions](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/discussions/22)
- [BC-250 memory guide](https://github.com/akandr/bc250) (same chip family; TTM limit)
- [Tom's Hardware on the PS5LM fork](https://www.tomshardware.com/video-games/playstation/jailbroken-ps5s-can-now-run-local-ai-models-at-over-100-tokens-per-second-fork-of-ps5lm-goes-native-and-accesses-gpu-and-more-ram), [Wccftech on 27B on a PS5](https://wccftech.com/jailbroken-ps5-local-ai-server-27b-llm/)
