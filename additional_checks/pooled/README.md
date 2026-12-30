# Pooled ID 1 sensitivity and random-order gains

From `additional_checks`, run `python -B pooled/check.py` with Python 3.12 and its standard library. The script reads the two public event streams, the ID 1 plan and the order table. It writes JSON to standard output.

The original 24 and diagnostic eight blocks used different logging. The pooled analysis retains those weights and excludes commissioning. Each block pairs one episode of each format. Counts cover all scheduled receipts. A missing notice counts once per moving radio lacking the complete old shared frame. Exact two-sided McNemar tests use episode completion or at least one missed notice per episode.

The radio projection transfers the observed two-wave verification fractions to 16 separate receivers with individual replies. For each format, multiply the scheduled energy by the episode count and divide by the total verified. The packet and fixed listening models hold costs constant across blocks.

Each result array reports the estimate and the lower and upper 95% percentile limits. Both runs reset Python's seed to 5801 and draw 100,000 samples of whole blocks with replacement. One draws 32 blocks together. The other draws 24 original and eight diagnostic blocks separately. Endpoints use ranks 2,500 and 97,500. Intervals reflect variation in grouped delivery only.

For paid changes at 135 context bytes and 235 body bytes, the reported percentage compares totals over the same 2,048 orders. The script separately computes the mean of individual percentage gains. All three 16-owner layouts share the same draws. The 32-owner check uses adjacent-pair labels.
