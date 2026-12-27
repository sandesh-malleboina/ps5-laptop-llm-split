# One coding model across the PS5 and the Dell laptop: plan

Written 2026-12-25. Everything marked "measured" was run on these two machines today. Everything else is from the sources at the end and still has to be proven here.

## 1. What we have (measured)

| | PS5 (Linux, Bazzite) | Dell G5 5505 (Windows 11 Home) |
|---|---|---|
| CPU | 8-core Zen 2, AVX2 | Ryzen 5 4600H, 6 cores |
| Memory | 14,435 MiB, shared between system and GPU | 15.4 GB as one single stick (single channel, slow for CPU inference); 4.7 GB free under Windows |
| GPU memory a model can use | 7.2 GB today (default limit), about 13 GB after raising the TTM limit and closing the desktop | RX 5600M: 6,128 MiB, 5,333 MiB free |
| Disk free | 168 GB | 23 GB |
| State | Graphics stack stuck since the Bluetooth bug: nothing GPU can run until Linux is restarted | Fine; llama.cpp Vulkan build installed and sees the RX 5600M |

The cable between them: gigabit, about 1 ms, 31 to 72 MB/s measured file copy.

Together that is about **18 GB of GPU memory** (13 + 5.3) with the PS5 desktop closed, about 16 to 17 GB with it open.

## 2. Which models (checked 2026-12-25)

| Model | Released | Kind | Context | What fits |
|---|---|---|---|---|
| **Qwen4-35B-A3B** | 2026-12-03 | 35B, only about 3B used per token (fast on weak GPUs) | 1M tokens native | PS5 alone: 2-bit (`UD-IQ2_XXS`, Unsloth's pick for 12 GB). PS5 + laptop: 3-bit (`UD-Q3_K_XL`, their pick for 16 GB). 4-bit wants 24 GB, more than our GPUs have. Its 11.5 GB lookup table is read from SSD and does not use memory. |
| **Qwen3.8-27B** (the model in the video) | 2026-08, quant files renewed 2026-11-11 | 27B dense | 262,144 tokens native | PS5 alone: `UD-IQ3_XXS` 10.93 GB (downloading to `models/` now) or `UD-IQ3_S` 12.04 GB. PS5 + laptop: `UD-IQ4_XS` 14.35 GB or `UD-Q4_K_S` 15.36 GB with room for context; `UD-Q4_K_M` 16.56 GB is tight. |
| Qwen3.8-Flash-Next (the video's "177B") | 2026 | 125B + 51B table | | Too big: 4-bit is about 85 GB. |
| DeepSeek-V4.1-Flash-1214 | 2026-12-14 | 552B + table | 1M | Too big: 64 to 86 GB of memory. |

- **Latest and best for coding in our size:** Qwen4-35B-A3B by the published numbers (Unsloth quotes 61.8 on DeepSWE v1.1; Qwen's own card gives Qwen3.8-27B 42.2 on the same benchmark). These are vendor figures from two different pages, not my measurements.
- **What is not known:** whether Qwen4 at 2 or 3 bits beats Qwen3.8-27B at 4 bits for real coding work. Fewer bits cost accuracy. The honest way is to run both here on the same tasks.
- **Context:** both models natively take far more context than our memory allows. The limit here is memory. The video reached 60k to 80k tokens on a PS5 alone with the 3-bit 27B. Reading a long prompt is the slow part (about 200 tokens/s in the video), so a full 60k context takes minutes the first time.
- Other names that appear in 2026 buying guides and that I did not check: Gemma 4 26B-A4B, Gemma 4 12B, Devstral Small 2.

## 3. Ways to split the work

1. **Split one model by layers with llama.cpp RPC (recommended first).**
   The PS5 runs `llama-server` and holds the model files; the laptop runs `ggml-rpc-server` on its RX 5600M and receives its share of the layers over the cable. One API address for your tools.
   - Proven today: the laptop worker is running, and the PS5 lists it as device `RPC0: 169.254.1.2:50052 (6128 MiB, 5333 MiB free)`.
   - Still to measure: tokens per second with a real model (waiting for the download; see section 6).
   - What it buys: 4-bit instead of 3-bit for the 27B model, or a much longer context.
   - Caveats: llama.cpp calls RPC proof-of-concept and insecure, so the worker listens only on the cable address behind a firewall rule limited to the Ethernet port. If the laptop sleeps or the cable drops, the model stops.
2. **Split by job instead of by layers.**
   The PS5 runs the big model alone. The laptop runs a small fast model in its 5.3 GB for code completion or embeddings. Nothing breaks when one machine is off. This is the fallback if RPC turns out slow or fragile.
3. **PS5 alone with a model that uses few parameters per token** (Qwen4-35B-A3B at 2-bit). Simplest; the laptop stays free.
4. **Other cluster tools** (exo, GPUStack, prima.cpp): not evaluated today. From what I knew before today, they either sit on this same llama.cpp RPC or favour Apple and NVIDIA hardware; I did not re-check that.

Not worth doing: putting layers on the laptop's CPU or its integrated GPU. Both run from the single memory stick and would slow every token.

## 4. Order of work

| Step | Who | What | Needs |
|---|---|---|---|
| 0 | You | Restart Linux on the PS5 | The jailbreak again, or `~/ps5-linux/warm-reboot.sh` |
| 1 | Me | PS5 alone: raise the TTM limit, run the Vulkan build with Qwen3.8-27B 3-bit, measure tokens/s and the largest context, with and without the desktop | Step 0 |
| 2 | Me | Add the laptop worker, load a 4-bit file, measure again, pick the better of the two | Step 1 |
| 3 | Me | Same two measurements with Qwen4-35B-A3B | About 25 GB more download |
| 4 | Me | Make it permanent: server starts by itself on the PS5, worker starts by itself on the laptop, one address for your coding tools (`http://169.254.1.1:8080/v1`) | Your choice of model |
| 5 | Optional | Linux on the laptop from your USB stick (section 5) | The stick, plugged into the PS5 |

## 5. Linux on the laptop from the USB stick

Measured on the laptop: Secure Boot is on, BitLocker is off, the internal disk has 23 GB free, and no USB stick is plugged into either machine right now.

- **What Linux would change:** about 10 GB more free memory (Windows and its background apps hold 10.7 of 15.4 GB), no Windows updates or sleep in the middle of a job, nothing else. The 6 GB of video memory is the same on both systems.
- **So:** for the job of "GPU worker for the PS5" Windows already works, as shown today. Linux is the tidier long-term setup, not a requirement. I would first measure on Windows, then build the stick and measure the difference.
- **How I would do it:**
  1. You plug the stick into a rear USB port of the PS5. It will be erased. 16 GB or more, USB 3 preferred.
  2. From here I write a small Linux without a desktop onto it: signed for Secure Boot, AMD graphics firmware included, my SSH key, a fixed address on the cable, and the RPC worker starting by itself at boot.
  3. You move the stick to the laptop, press F12 at the Dell logo and choose the stick. That is the only step at the laptop.
  4. Nothing is written to the laptop's internal disk. Pull the stick and it boots Windows as before.
- Needs the PS5 restart first (disk tools hang in the stuck session).
- Ruled out: dual boot on the internal disk (no space), Linux inside Windows through WSL2 (no direct Vulkan access to this GPU), boot-menu tools that need a Secure Boot key enrolled by hand.

## 6. Test results

### 2026-12-25 06:25, split across the cable with the real model (PS5 processor + laptop GPU)

The PS5's own GPU could not take part (Linux not yet restarted), so the PS5 side ran on its processor. This proves the split works; it is not the speed to expect.

Model: `Qwen3.8-27B-UD-IQ3_XXS.gguf` (10.93 GB, 64 layers). PS5: llama.cpp b13704 processor-only build, 8 threads. Laptop: `ggml-rpc-server` on the RX 5600M under Windows, reached over the cable. `llama-bench`, 128 prompt tokens, 32 generated, one run each. Raw log: `bench/split-cpu-plus-laptop-gpu.log`.

| Layers on the laptop GPU | Layers on the PS5 processor | Prompt reading | Generation |
|---:|---:|---:|---:|
| 28 | 36 | 11.9 tokens/s | 1.64 tokens/s |
| 14 | 50 | 10.0 tokens/s | 1.35 tokens/s |

What this shows:
- The new model architecture loads and runs through RPC onto an AMD card under Windows without errors.
- Moving more layers to the laptop makes it faster, so the laptop GPU is doing real work.
- With the PS5's processor in the path it is far too slow to use (the video reports 16 tokens/s on the PS5's GPU alone). The PS5 GPU is essential.
- The 14-layer run may be slowed by memory pressure on the PS5 (only 7.2 GB was free for 8.5 GB of layers), so I do not derive a per-layer speed for the laptop from these two numbers.

### 2026-12-25 11:23, both GPUs (PS5 GPU + laptop GPU), 3-bit 27B

After the PS5 restart. Same model file, all 64 layers on the two GPUs, llama.cpp's default split (about 56 % PS5, 44 % laptop), PS5 desktop running, `llama-bench` with 512 prompt tokens and 64 generated, two runs. Raw log: `bench/split-gpu-plus-gpu.log`.

| Setup | Prompt reading | Generation |
|---|---:|---:|
| PS5 GPU + laptop GPU over the cable | 122.2 tokens/s | 10.8 tokens/s (plus or minus 0.6) |
| For comparison, the video's PS5 GPU alone (not measured here) | about 200 | 16 |

Also measured that morning:
- Writing a higher value to `/sys/module/ttm/parameters/pages_limit` does **not** enlarge the GPU's usable memory on this kernel: it stayed at 7,217 MiB and llama.cpp still saw 7,729 MiB. The limit has to be set at boot (`ttm.pages_limit=` in `/boot/efi/cmdline.txt`). The value was put back afterwards.
- With the desktop, Steam, Chrome and the Claude sessions open the PS5 uses 4.4 GB, so the 10.9 GB model cannot sit on the PS5 alone today (14.4 GB in total). The split put about 6 GB on the PS5 and about 5 GB on the laptop, which is why it fits.

Not measured: PS5 GPU alone, any 4-bit file, how much context fits, multi-token prediction, Qwen4.

Still open, to measure right after the PS5 restart:
1. PS5 GPU alone, 3-bit: tokens/s and largest context (the video's 16 tokens/s and 60k to 80k).
2. PS5 GPU + laptop GPU, 4-bit: does the extra accuracy cost speed? If the laptop's share makes generation slower than the PS5 alone, the split is worth it only for the 4-bit quality or the longer context, and way 2 or 3 from section 3 becomes the everyday setup.

## 7. Research for the new target: 100k context first, then speed (2026-12-25 afternoon)

The user's decisions: 100k tokens of context is the first goal, speed is the second; no Linux on the laptop; start nothing until told. Nothing in this section was run. Figures are calculated from the model file's header, from the 11:23 test, or taken from the sources named.

### 7.1 What 100k tokens cost in memory (Qwen3.8-27B, exact from the file header)

Header values: 64 layers plus 1 multi-token-prediction layer, 16 of the 64 use ordinary attention (`full_attention_interval = 4`), 4 key/value heads of 256 each. So each token of context stores 16 x 2 x 1,024 = 32,768 numbers.

| Context memory precision (`-ctk` / `-ctv`) | Per token | 100k tokens |
|---|---:|---:|
| default (`f16`) | 64 KB | 6.1 GiB |
| 8-bit (`q8_0`) | 34 KB | 3.2 GiB |
| 4-bit (`q4_0`) | 18 KB | 1.7 GiB |

- Model file: 10.2 GiB. Work buffers: about 0.5 GiB (estimate). Multi-token prediction: 1 to 2 GB extra (Unsloth).
- 100k with 8-bit context memory therefore needs about 13.9 GiB, or 15 to 16 GiB with multi-token prediction.
- The PS5 has 14.1 GiB in total and Linux needs about 1.2 GiB without a desktop, so **the PS5 alone cannot hold the 27B model with 100k**. It would only fit with 4-bit context memory, with no margin, and 4-bit context memory costs accuracy.
- With the laptop's 5.2 GiB: fits. PS5 desktop closed: the laptop carries about 17 % (30 % with the desktop open).
- A 4-bit model file (13.4 GiB) plus 100k does not fit on the two chips. At 100k the model stays 3-bit.
- The video's "60k with desktop, 70 to 80k without" only adds up with 8-bit context memory (60k at the default would need 3.7 GiB on top of the model and the desktop). I could not see his flags, so this is an inference.

### 7.2 Ways to use the laptop (llama.cpp `docs/multi-gpu.md` and `--help` of build b13704)

| Way | What it does | For this setup |
|---|---|---|
| Layer split (`--split-mode layer`, default) | Each chip holds a block of layers and their context memory; the chips take turns | The one that works. The docs say it is the mode that tolerates a slow link. |
| Tensor split (`--split-mode tensor`, experimental) | Both chips work on every layer at the same time | Not usable: several exchanges per layer over a 1 ms cable (my estimate: over 128 ms per token before any computing), tuned for NVIDIA cards in one PC, and it refuses compressed context memory, which 100k needs. |
| Draft model on the laptop (`--spec-draft-device`) | A small model on the laptop guesses tokens, the PS5 checks several at once | Not useful: the 27B has its own guesser built in (`nextn_predict_layers = 1`), and at 100k the PS5 cannot hold the model alone anyway. |
| Second small model on the laptop | Side jobs: autocomplete, summaries | Competes for the same 5.2 GiB the layer split needs. Not both at 100k. |
| Laptop as the place to work | Editor and agent on the laptop, PS5 desktop closed | Frees about 3 GiB on the PS5, so fewer layers sit on the slower laptop chip. |

### 7.3 Speed levers after 100k is reached, in order

1. Boot-file memory setting on the PS5 (required for everything).
2. 8-bit context memory (required for 100k).
3. Close the PS5 desktop while serving: laptop share falls from about 30 % to about 17 %.
4. Keep context checkpoints on (the default). This model cannot rewind its state, so with `--ctx-checkpoints 0` every follow-up re-reads the whole prompt (llama.cpp issue 32316, comments). A cold read of 100k takes an estimated 12 to 15 minutes.
5. Built-in multi-token prediction (`--spec-type draft-mtp --spec-draft-n-max 2`): 1.2 to 1.3 times faster generation in Unsloth's tests. Costs 1 to 2 GB, and on a two-chip layer split an open bug slows prompt reading by 24 to 39 % or more (issue 27428).
6. Repeated-text speed-up (`--spec-type ngram-mod`, 16 MB): helps when the model re-types code it has already seen. Gain depends on the work.
7. Qwen4-35B-A3B instead of the 27B: see 7.5.

### 7.4 Known bugs that touch this plan (all open on 2026-12-25)

- 34917: the RPC worker's memory grows with every request until it runs out, after 20 to 30 minutes of agent use. Reported on a PS5 (Oberon, GFX1013, 14 GB) with a Radeon worker; a fix is attached but not merged. Not checked whether build b13704 has it.
- 35582: Qwen4-35B-A3B gives garbled text on an RX 5700 XT under Windows Vulkan, the same chip family and system as the laptop.
- 23577: endless "////" output with multi-token prediction after long sessions; reported for Qwen3.6-27B, Qwen3.8-27B and Qwen4.
- 34857: on a board with the PS5's chip, real generation was 4 times slower than `llama-bench` showed, because `llama-bench` skips the step of reading results back. A maintainer says RADV's default setup avoids it; `--backend-sampling` avoids it too. So the 11:23 figure (10.8) is a `llama-bench` figure and has to be confirmed with real generation.
- The 11:23 test measured speed only. It did not check that the text coming out of the split is correct.

### 7.5 Expected numbers at 100k (estimates, nothing measured at this depth)

Per-layer times worked back from the 11:23 test, assuming the PS5 alone does the video's 16 tokens/s: PS5 about 1.0 ms per layer, laptop about 2.1 ms per layer including the cable.

| Setup | Generation, start of session | Generation, context full | Cold read of 100k | How sure |
|---|---:|---:|---:|---|
| 27B 3-bit, PS5 + laptop, PS5 desktop open | 11 to 12 tokens/s | about 9 | about 14 min | Calculated from the 11:23 test |
| Same, PS5 desktop closed | about 13 | about 10 | about 12 min | Calculated |
| Same, plus multi-token prediction | about 15 | about 12 | slower (bug 27428) | Low to medium |
| Qwen4-35B-A3B across both chips | 30 to 50 | unknown | 4 to 7 min | Low |

The Qwen4 row rests on one report (issue 34753): two BC-250 boards (the PS5's chip, 16 GiB each) on a 1 Gbit cable with layer split, 3-bit file, 8-bit context memory, multi-token prediction: 431 tokens/s prompt reading and about 60 tokens/s generation at 128k depth. That was a privately patched build with two equal boards; here the second machine is a 6 GB laptop chip with bug 35582 open against its family. Whether Qwen4's 3-bit file plus 100k fits in our memory is not calculated (no file header here).

## 8. Measured on the PS5 alone (2026-12-25, 23:25 to 23:40; laptop was off)

The user said to close all apps and start the model in its best state. The laptop was unreachable (cable without carrier since 18:25), so only PS5-side checks were possible. Desktop, Steam, Chrome, Wispr and four Claude sessions were open during them.

**Exact memory need** (`llama-fit-params`, a dry run that loads nothing; 3-bit file, `-c 100000 -np 1 -fa on -ctk q8_0 -ctv q8_0`, everything offloaded):

| Part | MiB |
|---|---:|
| Model on the graphics chips | 9,685 |
| Context (3,320 attention memory + 150 recurrent state) | 3,477 |
| Work buffer on the PS5 chip (the laptop's comes on top, not measured) | 622 |
| Host side (input table 397 + buffer 137) | 535 |
| Total | 14,319 |

One layer is about 136 MiB of model plus 54 MiB of context at 100k; the output layer alone is about 950 MiB. Context memory at 8-bit is 272 MiB per 8,192 tokens (33.2 KiB per token).

**What the chips offer without the boot setting:** PS5 7,729 MiB (7,461 free with apps open) and laptop 6,128 MiB (5,333 free with apps open), about 12.7 GiB usable with small margins. 100k with 8-bit context memory therefore leaves about 1.5 GiB (about 8 layers) for the PS5 processor.

**Probe 1, failed:** `llama-server -ngl 20 -c 8192 -fa on -ctk q8_0 -ctv q8_0 -fit off`. Graphics memory rose to 7,181 MiB, the kernel logged "Not enough memory for command submission", llama.cpp logged "device lost on Vulkan0", every request failed. Cause: without `--no-host` the processor-side tensors are placed in Vulkan host buffers, which count against the same 7.2 GiB limit.

**Probe 2, worked:** same command plus `--no-host`. Graphics memory peaked at 3,824 MiB (model 3,652 for 19 layers + output layer). The completion of a Python `is_prime` function was correct. Speed 1.49 tokens/s generation, 2.59 reading, with 45 layers on the processor: about 14.5 ms per processor layer per token. The processor-side model (6,329 MiB) is ordinary allocated memory, not a mapped file.

**Consequences for the launch:**
- Always pass `--no-host` on the PS5 when anything is left on the processor.
- Each context checkpoint is 150 MiB of ordinary memory (default 32 of them = 4.8 GiB): set `--ctx-checkpoints` to about 6 and `--cache-ram` low.
- Without the boot setting, the choices are: 100k with about 8 layers on the processor (estimate 5 tokens/s), about 55 to 65k with everything on the chips (estimate 11 to 12), or 100k with 4-bit context memory (fits, quality untested). With the boot setting, 100k at 8-bit fits on the chips.
- Not yet tested: anything with the laptop in this build's server, real generation speed of the split, 4-bit context memory, long-context correctness.

## 9. Reached: 100k context on both chips, and how good the model is (2026-12-27)

### 9.1 The running setup
- PS5 restarted once with `ttm.pages_limit=3407872` (graphics-memory limit 13,312 MiB for that boot only; `/boot/efi/cmdline.txt` untouched). Laptop on the Fedora stick as RPC worker (RX 5600M).
- Start line: `bench/split-test.sh 100000 1 -ngl 99 -ts 28,38 -ub 256` → `llama-server -c 100000 -np 1 -fa on -ctk q8_0 -ctv q8_0 --no-host --cache-ram 0 --ctx-checkpoints 4`, laptop 28 layers, PS5 38, all 66 on the chips. n_ctx 100,096, ready in 45 s. API and web chat on `http://127.0.0.1:8080` (PS5 only).
- Memory at a full window: PS5 graphics memory 9,935 MiB, PS5 RAM available down to 1.4 GiB (405 MiB swap used), laptop RX 5600M 5.65 to 5.9 GiB.
- The laptop's amdgpu resets the chip when one job takes longer than 2 s; that killed the worker at 74k tokens in the first run. Fixed with `amdgpu.lockup_timeout=60000,300000,60000,60000` in the stick's boot entry and `-ub 256` on the server. No reset since (90k read, about 3.5 hours of continuous generation).

### 9.2 Speed (measured, real generation)
| What | Result |
|---|---|
| Writing, short prompt | 14.1 tokens/s (12.0 over the first 64) |
| Writing, long reasoning runs (mean over 27 questions) | 13.9 tokens/s reasoning on, 13.2 off, 12.9 on 9,000-token runs |
| Writing at 90k depth | 8.3 tokens/s |
| Reading, 3k prompt | 135 tokens/s |
| Reading, 74k prompt | 108.7 tokens/s average (681 s) |
| Reading, 90k prompt | 98.9 tokens/s average (917 s) |
| Follow-up question in the same mode at 90k | 135 new tokens read, 53 s in total |
| Follow-up after switching reasoning mode | full re-read, 939 s |

### 9.3 Ability: 27 closed-book questions (15 logic, 12 coding with hidden tests)
Files in `bench/eval/` and `bench/exam/`. One run each, so read the numbers as rough.

| Model and mode | Logic (15) | Coding (12) | Time |
|---|---|---|---|
| Claude Sonnet 5.6 (subagent) | 15 | 12 | 40 s |
| Claude Haiku 5.5 (subagent) | 15 | 12 | 67 s |
| Local, reasoning on, 3,500-token budget | 13 | 5 (7 unfinished) | 53 min |
| Local, reasoning on, 9,000 tokens for the 8 unfinished | 14 | 7 (5 unfinished) | 103 min if run that way from the start |
| Local, reasoning off, 2,500 tokens | 13 | 8 | 27.5 min |
| Rule "reasoning on, and if the budget runs out answer with reasoning off" (worked out from the runs above, not a separate run) | 14 | 11 | about 108 min |

- With reasoning on, every coding answer it finished passed (7 of 7). The five it never finished (C02, C03, C07, C11, C12) each spent 9,000 tokens (about 12 minutes) re-checking test cases it had invented, with about 30,000 characters of reasoning and no answer.
- With reasoning off it always answers, with real bugs in 4 of 12 (C04 NameError, C08 only one of two bugs fixed, C10 fails a case, C12 does not merge touching intervals) and two logic misses (L07 cut off, L08 wrong).
- The one logic miss with reasoning on (L03) had the right reasoning and a mistyped final answer (`ANBCKC` for `ANBKCK`).
- Tool calling: 4 of 4 checks right (correct tool, correct arguments, no call when none was needed).

### 9.4 Near-full window (89,917 tokens of Python source with planted facts)
Five facts at 3, 25, 50, 75 and 97 % depth: 5 of 5 values and 5 of 5 names. A sum that needs all five: right (96336). A bug planted in `median_of_sorted`: found and fixed.

### 9.5 Published figures (vendor or third-party, not checked here)
Qwen3.8-27B full precision: SWE-bench Pro 61.7, Terminal-Bench 2.1 73.0, DeepSWE 1.1 42.2. Haiku 5.5: SWE-bench Pro 64.8 (max effort). Sonnet 5.5: 81.3. A third-party table has the 3-bit file at 86.0 % against 87.0 % for full precision on 800 single-step items. Estimate (not measured) for this 3-bit file on SWE-bench Pro: 45 to 55; with this setup's speed and 100k window more like 35 to 45.

### 9.6 Not done yet
Speed work (MTP, ngram-mod lookup, other splits, larger ubatch on the laptop only, Qwen4-35B-A3B). Trials that raise the PS5's per-job time are risky: the PS5's own 2 s limit cannot be changed without a restart, and a reset there would hit the desktop this session runs in.

## 10. Harness, layout and game checks (2026-12-27 afternoon)

| Question | Measured answer |
|---|---|
| Pi or Claude Code on the local model | One-shot task: Pi 39 s, Claude Code (minimal mode) 52 s. Interactive task: Pi 40 s; Claude Code stalled over 110 s on a background request. Pi does not ask before running commands. Launchers `pi-local`, `claude-local`. |
| Server on the laptop, PS5 as worker | Writing 10.7 to 11.1 tokens/s (PS5-hosted 14.0), reading 150 tokens/s at 3k (135), PS5 RAM available 4.0 GiB (about 2). Not kept. |
| PS5 alone | 100k needs 14,320 of 14,435 MiB: no. About 48k fits without the desktop. |
| Assassin's Creed on the larger limit | 121 fps average, 1 % low 72, 2 stutters on the second run (115 / 63 / 5 before). |
| Alyx on the larger limit | On automatic it climbs to level 8 and 52 fps; pinned to level 3 it is 68 to 78 fps (57 to 68 before). Pin stored in the game's `autoexec.cfg`. Menu 73 fps at level 3 (90 before), unexplained. |

## 11. Agent set-up for a small model (2026-12-27 evening)

What was changed after the user asked for starting instructions, tricks for small models and use of spare resources:

| Change | Measured effect |
|---|---|
| Thinking cap (`--reasoning-budget 3000` + closing message) | The five coding tasks that used 9,000 tokens without answering now answer in 3,300 to 3,800 tokens and all pass. |
| Built-in look-ahead (`--spec-type draft-mtp`, 2 tokens, q8 draft cache) | Code writing 14.0 -> 18 to 20 tokens/s; prose and thinking unchanged; reading 152 -> 141 tokens/s; +1.0 GiB on the PS5. |
| Starting instructions (317 words) + three guides read on demand | Same snake request: before, 25 minutes into a three.js 3D game with 19,660 tokens of conversation and no result; after, a tested 2D game in 8 min 19 s with 8,388 tokens. |
| Reasoning left out of the history, auto-compaction at 70 % | Conversation stays small; the cache still holds between steps. |
| Agent user blocked from both graphics chips (udev) | It cannot disturb the model even if it tries. |
| `show FILE` | The agent can put its result on the laptop's screen. |
| Not taken: bigger window (112k to 120k fits without look-ahead) | The PS5's RAM cannot hold look-ahead and a bigger window together. |

Sources for the ideas: Unsloth's Qwen3.8 page (sampling, thinking effort, look-ahead needs 1 to 2 GB), the little-coder project (small cold start, skill cards, thinking budget, no whole-file rewrites, stop instead of retrying), llama.cpp's chat settings (auto-compact, exclude reasoning, system message).

## Sources

- llama.cpp at tag b13704: `docs/multi-gpu.md`, `docs/speculative.md`, `tools/server/README.md` (copies in `refs/llamacpp-b13704/`), and `llama-server --help` of the local build
- llama.cpp issues [32316](https://github.com/ggml-org/llama.cpp/issues/32316), [27428](https://github.com/ggml-org/llama.cpp/issues/27428), [34917](https://github.com/ggml-org/llama.cpp/issues/34917), [35582](https://github.com/ggml-org/llama.cpp/issues/35582), [23577](https://github.com/ggml-org/llama.cpp/issues/23577), [34857](https://github.com/ggml-org/llama.cpp/issues/34857), [34753](https://github.com/ggml-org/llama.cpp/issues/34753)
- [Unsloth MTP guide](https://unsloth.ai/docs/models/mtp)
- [Qwen4-35B-A3B on Hugging Face](https://huggingface.co/Qwen/Qwen4-35B-A3B), [Unsloth Qwen4 guide](https://unsloth.ai/docs/models/qwen4)
- [Qwen3.8-27B model card](https://huggingface.co/Qwen/Qwen3.8-27B), [Unsloth Qwen3.8 guide](https://unsloth.ai/docs/models/qwen3.8), [file sizes](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF)
- [Qwen3.8-Flash-Next README](https://raw.githubusercontent.com/QwenLM/Qwen3.8-Flash-Next/main/README.md), [Unsloth DeepSeek-V4.1-Flash guide](https://unsloth.ai/docs/models/deepseek-v4.1-flash)
- [llama.cpp RPC README](https://github.com/ggml-org/llama.cpp/blob/master/tools/rpc/README.md), [llama.cpp builds](https://github.com/ggml-org/llama.cpp/releases)
- [BC-250 guide](https://github.com/akandr/bc250) and [BC-250 llama.cpp fork](https://github.com/TechMakesArt/llama.cpp-bc250) (same chip family as the PS5)
- Buying guides consulted for the "others" line: [InsiderLLM](https://insiderllm.com/pdfs/best-local-coding-models-2026.pdf), [Kilo](https://kilo.ai/best-local-llm-for-coding)
- The video notes: `video-notes.md`
