# External Case Studies

This directory vendors the small, fixed external fixtures used by the
scope-safe evaluation upgrade. They are intentionally limited in number and are
treated as auxiliary case studies, not as the main benchmark backbone of the
thesis.

## Bayesian-network fixtures

- `bn/asia.bif`
- `bn/child.bif`
- `bn/alarm.bif`
- `bn/insurance.bif`
- `bn/water.bif`
- `bn/hailfinder.bif`
- `bn/hepar2.bif`
- `bn/win95pts.bif`

Source: canonical public networks from the bnlearn Bayesian Network Repository.

Benchmark protocol:

- load the DAG structure from `.bif`,
- moralize the DAG,
- triangulate the moral graph with a fixed `min_fill` heuristic,
- benchmark only the resulting chordal graph.

## Sparse-matrix fixtures

- `sparse/will57.mtx`
- `sparse/bcsstk03.mtx`
- `sparse/nos4.mtx`
- `sparse/ash85.mtx`
- `sparse/can_61.mtx`
- `sparse/dwt_72.mtx`
- `sparse/steam3.mtx`
- `sparse/can_73.mtx`
- `sparse/dwt_87.mtx`

Source: named public matrices from the NIST Matrix Market / Harwell-Boeing
collections.

Benchmark protocol:

- read the sparse pattern from `.mtx`,
- symmetrize it into an undirected structural graph,
- build the fill graph with a fixed `min_degree` elimination heuristic,
- benchmark only the resulting chordal graph.

## Native interval fixtures

- `interval/refgene_chr17_dense80.bed`
- `interval/refgene_chr19_dense80.bed`
- `interval/refgene_chr22_dense80.bed`
- `interval/refgene_chrX_medium80.bed`
- `interval/refgene_chr6_low80.bed`

Source: UCSC `hg38` `refGene` transcript table, vendored here as five fixed
`BED`-style slices spanning dense, medium, and low-overlap regimes.

Benchmark protocol:

- read transcript intervals from the local `.bed` slice,
- construct the interval-overlap graph directly,
- do **not** apply moralization, fill completion, or any extra chordalization,
- benchmark the native interval graph as-is.

These fixtures are intentionally small and fixed. They are not meant to be a
general genomics pipeline; they exist only to provide one natural external layer
that does not depend on transforming a non-chordal source into a chordal input.

## Scope note

These inputs were added to reduce the "synthetic-only" limitation of the
empirical section while keeping the thesis centered on the `MCS End-Vertex`
problem on chordal graphs. The benchmarked objects remain chordal graphs; the
external provenance is methodological support, not a separate contribution on
Bayesian networks, sparse linear algebra, or genomics.
