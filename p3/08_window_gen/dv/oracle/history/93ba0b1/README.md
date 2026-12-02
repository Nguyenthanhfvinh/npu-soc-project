# Original adjacent-span fixtures

The copies below preserve the byte-for-byte `b_after_suffix` files from the Part 1 freeze at `93ba0b1`. At address `0x10010048`, both original DDR images have the guard word `5a5a5a5a5a5a5a5a`. The independent smoke input expects bytes `7bc684beb5758b18` and the full input expects `2e105903e82c0057`, in increasing-address order.

| Original SHA-256 | Smoke | Full |
|---|---|---|
| Campaign aggregate | `aaaebdc6161a244016a7f6b5f80df53dfc5d1f41c377d3d2a01cee568fa79b79` | `13d4005d037128f321293014eb7919c802486f597d60b279479e42389cdae723` |
| `ddr.txt` | `31f16bb3ad56343ad7f690bbfa71ee517a9f4f4011ac5b196a9cbe56f5290a17` | `08dbf1cbe3bd27c9f002d07469acd870d7e2270430ebbe590de0729e1715f10c` |
| `exp_a.txt` | `42dfd73f29aec73163c46dfa1ccddd965bf415783ee29ec532867d73137bcd28` | `71bb9cadff7ffd2909261b105ee78ba3fca698298011bfb20623e6676cd87003` |
| `exp_c.txt` | `e2644be50ecf80aba3463ace1dc32ad5774f522b86a77a154acee55a95e687e1` | `3fc7602191550733f6053c17e5649b1dd44c45c67bb0cc50d4d6c3bb8a4f6e8a` |
| `exp_src.txt` | `a1747941036a7533044d8455452ed71165ca7f54d0bea48b5335c3e386b6e8e7` | `a1747941036a7533044d8455452ed71165ca7f54d0bea48b5335c3e386b6e8e7` |
| `job.txt` | `2f08ced2f4a73611967e2d60dc6223af2137a4159634ade206d58f99655f82c0` | `2f08ced2f4a73611967e2d60dc6223af2137a4159634ade206d58f99655f82c0` |

The revision above identifies the original manifest. The [current manifest](../../../ORACLE_MANIFEST.md) identifies the corrected vectors.
