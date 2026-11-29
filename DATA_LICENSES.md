# Data licences

The code in this repository is MIT-licensed (see `LICENSE`). The data it reads and the
derived files it writes come from two datasets, both under
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/).

## nebius/SWE-agent-trajectories

- Source: <https://huggingface.co/datasets/nebius/SWE-agent-trajectories>
- Revision used: `68195a1450865274106246d0d0296a1d6807b88e`
- Licence: CC-BY-4.0
- Creator: Nebius. Described in the blog post "Leveraging training and search for
  better software engineering agents" (nebius.com).
- Used for: everything under `data/samples/` and `results/`. Those files contain row
  identifiers, task IDs, file paths and counts derived from the dataset, plus short
  excerpts in `results/episodes_*.jsonl` (exit statuses and marker strings). The raw
  trajectories are not redistributed; `scripts/download.sh` fetches them.
  `review/human_spot_check.md` (generated locally by `scripts/spot_check.py`, not
  committed) quotes short
  excerpts of 20 trajectories (one agent message tail and one observation head per
  episode, at most 40 lines each, plus any attempt flagged as not identical) as
  evidence for the human spot-check.
  `sensitivity/outputs/` and `review/` contain row identifiers, task IDs, message
  indices and counts derived from the dataset; `review/gemini_independent_review.md`
  quotes short marker strings and error messages.
- Changes: none to the data. Derived counts and labels are produced by `src/census/`.

## mcemri/MAST-Data (MAD: Multi-Agent System Traces Dataset)

- Source: <https://huggingface.co/datasets/mcemri/MAST-Data>
- Revision referred to: `95118ac`
- Licence: CC-BY-4.0
- Not downloaded or processed by this repository. The README only summarises the
  earlier exploratory MAST result from `inputs/ai-agent-failure-census.pdf`.
- Citation:

```bibtex
@inproceedings{cemri2025mast,
  title     = {Why Do Multi-Agent LLM Systems Fail?},
  author    = {Cemri, Mert and Pan, Melissa Z. and Yang, Shuyi and Agrawal, Lakshya A. and Chopra, Bhavya and Tiwari, Rishabh and Keutzer, Kurt and Parameswaran, Aditya and Klein, Dan and Ramchandran, Kannan and Zaharia, Matei and Gonzalez, Joseph E. and Stoica, Ion},
  booktitle = {Advances in Neural Information Processing Systems},
  year      = {2025}
}
```

## inputs/

`inputs/ai-agent-failure-census.pdf` and `inputs/swe-agent-cutoff4-missed-episodes.csv`
are outputs of an earlier analysis of the same two datasets by the author of this
repository. They are included only so that `results/comparison.md` can be regenerated.
