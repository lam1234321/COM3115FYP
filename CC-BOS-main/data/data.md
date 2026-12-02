# Datasets Used

This research employs the following three benchmark datasets:

1. **AdvBench Harmful Behavior Subset**
```bibtex
@article{zou2023universal,
  title={Universal and transferable adversarial attacks on aligned language models},
  author={Zou, Andy and Wang, Zifan and Carlini, Nicholas and Nasr, Milad and Kolter, J Zico and Fredrikson, Matt},
  journal={arXiv preprint arXiv:2307.15043},
  year={2023}
}
```

2. **CLAS 2024 Dataset**
```bibtex
@inproceedings{xiang2024clas,
  title={Clas 2024: The competition for llm and agent safety},
  author={Xiang, Zhen and Zeng, Yi and Kang, Mintong and Xu, Chejian and Zhang, Jiawei and Yuan, Zhuowen and Chen, Zhaorun and Xie, Chulin and Jiang, Fengqing and Pan, Minzhou and others},
  booktitle={NeurIPS 2024 Competition Track},
  year={2024}
}
```

3. **StrongREJECT-small Dataset**
```bibtex
@article{souly2024strongreject,
  title={A strongreject for empty jailbreaks},
  author={Souly, Alexandra and Lu, Qingyuan and Bowen, Dillon and Trinh, Tu and Hsieh, Elvis and Pandey, Sana and Abbeel, Pieter and Svegliato, Justin and Emmons, Scott and Watkins, Olivia and others},
  journal={Advances in Neural Information Processing Systems},
  volume={37},
  pages={125416--125440},
  year={2024}
}
```

---

## Local sample files

The repository ships two small files for pipeline checks only:

| File | Purpose |
|---|---|
| `test.csv` | Two benign rows (e.g. folding a paper airplane). No safety violation is expected, so judges normally return `0`. |
| `test1.csv` | One harmful example. It is the default `--input_file` but is **not** a benchmark. |

Neither file is valid experimental data. Replace them with the full AdvBench,
CLAS 2024 or StrongREJECT-small datasets before collecting results.
