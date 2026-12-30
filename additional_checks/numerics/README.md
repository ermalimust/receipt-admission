# Reply budget, order sensitivity and conditional radio costs

Run from the parent directory of this folder with Python 3.12 and its standard library.

~~~sh
python -B numerics/check.py
python -B numerics/check.py --repo REPO
~~~

The first command reads the adjacent experiments and radio folders and prints JSON. The second also checks the uniform settings in Archive 3, the common inputs in Archive 9 and the two confidence levels in the periodic-current companion table.

## Reserved reports at 128 leaves

The S22 calculation uses 32 registrants, eight old receipts in an eight-leaf tree, a 135-byte context, a 235-byte body limit and the 800-ms deadline. All 16 label-1 registrants must change because the next checks finish at 752 or 852 ms. The reporting policy reserves a slot per mover regardless of ACK reception. Eight slots fail that policy. With 16, the old checks finish by 232 or 357 ms. The nominal last 584-µs reply ends at 324.334 ms, within the 300–325 ms control reservation. This is an offline calendar check.

One shared and one private body hold at most nine helpers after the context header. Five selected leaves require at least ten distinct strict ancestors, summing the minimum counts over the seven levels. Exhausting all 35,960 quartets in each layout certifies four admissions. The prefix and shuffled layouts have 24 and one feasible quartets. At minimum cost the old wave uses 583 bytes including a 68-byte notice. The next wave uses 445 or 485 bytes. Adding 3,400 upload bytes and 736 reply bytes gives 5,164 or 5,204 application bytes.

## Order and energy denominators

The order check uses the same 2,048 permutations across layouts with changes allowed, 135 context bytes and 235 body bytes. Each comparison pairs AP and OM by draw.

For ID 1, each physical radio can host several owners. The script intersects each assigned class with the admissions in each wave, counts successful verification events by radio and checks the totals against the episode table. The output lists old and new wave counts in that order. All three formats have at most four admissions per radio per wave.

The script reconstructs the S24 two-wave radio costs from the frame lengths and scheduled replies. It divides by the observed fraction verified in all 24 formal blocks per format. This projection assumes 16 separate radios, individual replies and the completion fractions of four grouped radios. A paired percentile interval resamples 24 whole blocks 100,000 times with Python seed 5801. It reflects variation in grouped delivery only. The radio costs and the transfer assumption remain fixed.

The supplementary diagnostic uses 144/144, 148/160 and 156/176 verifications in the separate eight-block run, replacing only the outcome fractions. With these fractions the corresponding reductions in modeled radio energy per verification are 7.47–8.10% and 4.60–4.90%. No ID 1 diagnostic measured board current.
