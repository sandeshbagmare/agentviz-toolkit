# Reduction for time series and scatter plots

Research date: **2026-11-26**. Scope: public primary papers and project documentation; no claims about proprietary assistant implementations. Algorithm descriptions below are documented facts where cited. Consequences, examples, and toolkit guidance are explicitly identified as analysis. Repository behavior is distinguished from its implementation contract.

## What AgentViz chooses

The [implementation contract](../CONTRACT.md) chooses SQL aggregation for line charts and deterministic bounded sampling for scatter and box plots. A line first combines repeated x values; excessive groups are reduced through numeric or temporal x bins. Scatter retains actual points rather than inventing an averaged coordinate. All chart results must report `source_rows`, `filtered_rows`, `plotted_rows`, `strategy`, and warnings, with total returned rows at most `max_points`, including all color groups. `plotted_rows` counts returned rows, not the number of source observations represented.

**Implementation inspection boundary:** `src/agentviz/query.py` had not yet been written when this research was initially inspected on 2026-11-26. The preceding paragraph records the binding design, not a runtime verification. The contract does not select LTTB, MinMax, MinMaxLTTB, reservoir sampling, Datashader, a particular hash key, or calendar-aligned `time_bucket` calls. Those methods are comparison material here; their discussion is not a feature promise. The query module and its targeted tests are authoritative when available.

## Methods and the meaning of a plotted mark

| Method | What is returned | Useful property | Semantic loss or caution |
| --- | --- | --- | --- |
| LTTB | Selected original points from ordered buckets | Emphasizes changes in line geometry under a point budget | Does not guarantee every extremum, exact area, frequency content, or statistical representativeness. [S1][S2][S3] |
| MinMax | Minimum and maximum original observations in each bin | Retains both vertical extremes of each considered bin | Omits intermediate behavior; extrema must retain their original x values and chronological order. [S3][S4] |
| Reservoir | A fixed-size random sample without replacement | Each record has equal inclusion probability under the sampling model | Rare events can disappear; a sample is not the full distribution. [S5] |
| Hash-priority / bottom-k | Records with the smallest assigned ranks | Repeatable selection can be built from stable identifiers and a fixed hash | Statistical guarantees require suitable independent ranks; hashing duplicate value tuples is not the same as ranking unique records. [S6][S8] |
| Numeric/temporal bin aggregation | One aggregate for each occupied x bin and optional series | Answers a defined aggregate question within a bounded result | Mean or median can hide spikes; an aggregate coordinate need not correspond to an original observation. [S3][S9][S10] |

### LTTB and extrema selection

Steinarsson's reference LTTB implementation retains the first and last observations. For each interior bucket, it chooses the point maximizing triangle area with the previously selected point and the next bucket's average coordinate. Its buckets are based on input positions, so equal-size buckets need not span equal durations in an irregular time series. The original plugin requires strictly increasing x and does not support null gaps. These are the reference implementation's assumptions, not universal properties of every LTTB library. [S1][S2]

The MinMaxLTTB paper distinguishes selecting real observations from characteristic aggregation such as mean or median. It also gives an example where LTTB does not select a bucket's global extremum because another point forms a larger triangle. MinMaxLTTB preselects extrema and then runs LTTB over that smaller candidate set; this does not imply that every preselected extremum survives the final reduction. Its reported performance comparisons are the authors' experiments, not AgentViz measurements. [S3]

The tsdownsample project documents MinMax, LTTB, and a hybrid MinMaxLTTB that returns indices into original data. It separately exposes NaN policies and assumes sorted x without NaNs. [S4] **Analysis:** for spike inspection, retaining both extrema per bin offers a clearer local guarantee than a single mean. Preserve the x associated with each extremum: combining `min(x)` with `max(y)` can fabricate a point. MinMax can still omit lesser local peaks, event duration, and oscillations inside a bin. A single `max` series retains positive peaks but loses troughs; a single `min` series has the opposite limitation.

### Reservoir and hash sampling for scatter

Vitter's reservoir algorithms maintain a random sample from a stream whose final length need not be known. The elementary replacement rule admits the next record with probability `k / records_seen` and, when admitted, replaces a uniformly chosen reservoir entry. The retained sample requires space proportional to its size. [S5] **Analysis:** a uniform sample of 2,000 out of 10,000,000 eligible records includes one particular rare point with probability only `2,000 / 10,000,000 = 0.02%`. A missing spike or small cluster in that sample is not evidence that none exists.

Bottom-k assigns a rank to each item and keeps the k smallest; the cited paper defines ranks as independent random draws. [S6] **Analysis:** deterministic hash priorities approximate that construction only under appropriate hash and identity assumptions. An immutable unique record key distinguishes duplicate observations; hashing only `(x, y, color)` gives identical rows identical priority. That coupling can alter how multiplicity appears at the cutoff, even when selected coordinate values repeat exactly. Add explicit tie ordering and distinguish reproducible displayed values from stable record identity. A threshold hash filter alone has variable output size; a final bounded selection is needed for a hard `max_points` cap.

DuckDB documents that fixed-seed sampling is guaranteed reproducible only when it runs with one thread. Its `hash()` function may change across DuckDB versions. [S7][S8] **Analysis:** record the input content, filters, selected columns, algorithm, point budget, seed/key rule, ordering, and DuckDB version for reproducibility. Do not promise identical samples after a file reorder, engine upgrade, or query change without testing those cases. A hash-ordered sample is not automatically a statistically validated estimator.

Sampling retains point-level hover information but not exact density. Datashader's documented alternative aggregates points into pixel bins, with `count` encoding bin population. [S11] **Analysis:** that is a different representation and has different semantics; a scatter sample should not be labeled an exact density map. AgentViz's contract chooses sampled scatter, not a Datashader raster pipeline.

## Temporal binning and correct weighting

DuckDB supports timestamp grids with a configurable width and origin through `time_bucket`; calendar-month grids and fixed-duration grids have different documented default anchors. [S9] **Analysis:** this demonstrates one available binning primitive, not the specific SQL selected by AgentViz. A range-normalized arithmetic bin is also possible. A disclosure should identify the actual boundaries, representative x coordinate, and aggregate instead of describing all temporal reduction as “daily” or calendar aligned. UTC/fixed elapsed intervals and local civil-calendar intervals answer different questions, especially around daylight-saving transitions.

DuckDB's `AVG(y)` averages non-null y values; `COUNT(*)` counts rows while `COUNT(y)` counts non-null y values. [S10] **Analysis:** repeated-x grouping followed by wider binning must not compute an unweighted average of group means when the intended quantity is the mean over source observations. For example, one timestamp containing 100 zeros and another containing one value of 100 have a source-observation mean of `100 / 101`, approximately 0.9901. Averaging their two timestamp means instead gives 50.

For a bin combining groups j, a valid observation-weighted mean is `sum(sum_y_j) / sum(valid_y_count_j)`. Preserve sums and non-null counts, or aggregate original eligible rows directly into the final bins. Row counts that include null y values are the wrong denominator. Counts and sums combine by addition; extrema combine by taking the extremum; medians of subgroups cannot generally be recombined into the overall median from those medians alone. These are arithmetic consequences, not an additional supported AgentViz weighting API.

An observation-weighted mean also differs from an elapsed-time-weighted mean for irregular measurements. A frequently sampled interval receives more weight in the former. Neither LTTB nor arbitrary x binning silently supplies the latter. Temporal aggregation can obscure ordering and gaps within a bin; drawing a connected segment across unobserved time must not be mistaken for measured continuity. **Current limitation:** the contract exposes mean/min/max/median/sum/count, not an explicit duration-weighted or spike-envelope mode.

## Reading a reduced chart honestly

The following are analysis and review criteria derived from the contract and methods above, not unverified implementation claims:

- Read `source_rows` as all input rows and `filtered_rows` as rows after the user's filters. Null/nonfinite eligibility exclusions may make the population available for plotting smaller; disclose them rather than silently changing those meanings.
- Read one line-bin mark as an aggregate, and one sampled scatter mark as an actual selected record. Neither means “all source observations were rendered.”
- Keep color-series accounting within one global row budget. A bound of 2,000 per series is not a 2,000-row result if many series exist.
- Explain aggregation, sampling, and top-k truncation separately. Top-k omits categories by a ranking rule; it is not random sampling.
- Treat bounded browser payload as a result-size guarantee. It does not establish constant query time or constant peak memory: the engine may still scan, aggregate, or order a large source.
- Verify deterministic ties, duplicate-heavy scatter, unequal group sizes, a single spike, irregular timestamps, null gaps, constant x, and many color groups in targeted query tests before making corresponding product claims.

DuckDB also documents unordered SQL results and floating-point differences under parallel execution. [S12] **Analysis:** use an explicit final ordering for connected line marks and distinguish stable selection from bit-for-bit floating-point reproducibility. Sorting a result is necessary for a meaningful line; it does not restore information discarded by aggregation or sampling.

## Primary sources

All sources accessed **2026-11-26**. Live project documentation can change; this report does not claim that its newest documented functions are available in every installed DuckDB version.

- **[S1]** Sveinn Steinarsson, [flot-downsample project and reference limitations](https://github.com/sveinn-steinarsson/flot-downsample), linking the 2013 University of Iceland master's thesis.
- **[S2]** Steinarsson, [reference LTTB implementation](https://github.com/sveinn-steinarsson/flot-downsample/blob/master/jquery.flot.downsample.js).
- **[S3]** Jeroen Van Der Donckt et al., [MinMaxLTTB: Leveraging MinMax-Preselection to Scale LTTB](https://arxiv.org/html/2305.00332v1), 2023, especially sections 2.2 and 3 and Figure 2.
- **[S4]** predict-idlab, [tsdownsample algorithms, NaN policies, and assumptions](https://github.com/predict-idlab/tsdownsample#downsampling-algorithms--api).
- **[S5]** Jeffrey S. Vitter, [Random Sampling with a Reservoir](https://doi.org/10.1145/3147.3165), ACM TOMS 11(1), 1985; [paper copy](https://www.cs.emory.edu/~cheung/Courses/584/Syllabus/papers/RandomSampling/1985-Vitter-Random-sampling-with-reservior.pdf), section 2.
- **[S6]** Edith Cohen and Haim Kaplan, [Summarizing Data using Bottom-k Sketches](https://www.cs.tau.ac.il/~haimk/papers/p225-cohen.pdf), 2007.
- **[S7]** DuckDB, [Samples: reproducibility and reservoir semantics](https://duckdb.org/docs/2.0/sql/query_syntax/samples).
- **[S8]** DuckDB, [Utility functions: hash version caveat](https://duckdb.org/docs/2.0/sql/functions/utility#hashvalue).
- **[S9]** DuckDB, [Timestamp functions: time_bucket width and origin](https://duckdb.org/docs/2.0/sql/functions/timestamp).
- **[S10]** DuckDB, [Aggregate functions: NULL handling, AVG, COUNT, and ordering](https://duckdb.org/docs/2.0/sql/functions/aggregates).
- **[S11]** Datashader, [Pipeline: point aggregation and count](https://datashader.org/getting_started/Pipeline.html).
- **[S12]** DuckDB, [Non-deterministic behavior](https://duckdb.org/docs/current/operations_manual/non-deterministic_behavior).
