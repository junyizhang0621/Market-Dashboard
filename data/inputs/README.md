# Holdings Inputs

Optional local holdings files go here:

- `spy_holdings.csv`
- `qqq_holdings.csv`

Recommended columns:

```csv
ticker,name,sector,weight
NVDA,NVIDIA Corp,Information Technology,8.0
```

Weights can be either percentages such as `8.0` or decimals such as `0.08`; the pipeline normalizes them per index.
