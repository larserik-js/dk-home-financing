from pathlib import Path
import pickle

import numpy as np
import pandas as pd
import yaml


class OutputManager:
    def __init__(self, output_type_dir: str | None, base_dir: str):
        self._output_type_dir = output_type_dir
        self._base_dir = base_dir

    @property
    def _root(self):
        if self._output_type_dir is None:
            return Path(self._base_dir)
        else:
            return Path(self._base_dir) / self._output_type_dir

    def _prepare(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def file_path(self, filename: str) -> Path:
        return self._prepare(self._root / filename)

    def cache_path(self, filename: str) -> Path:
        return self._prepare(self._root / "cache" / filename)


def load_pkl(path):
    with open(path, "rb") as f:
        data = pickle.load(f)
    return data


def save_pkl(path, data):
    with open(path, "wb") as f:
        pickle.dump(data, f)


def get_urls_by_company(input_path):
    urls_by_company = np.loadtxt(fname=input_path, dtype=str, delimiter=",")
    return urls_by_company


def get_assets_df_from_xlsx(input_path):
    df = pd.read_excel(input_path)
    return df


def _read_yaml(yaml_file):
    with open(yaml_file, "r") as f:
        file_contents = yaml.safe_load(f)
    if file_contents is None:
        raise ValueError(f"YAML file is empty: {yaml_file}")
    return file_contents


def get_diversification_weights_from_yaml(yaml_file):
    weights = _read_yaml(yaml_file)
    return weights


def get_bond_cfg_from_yaml(yaml_file):
    bond = _read_yaml(yaml_file)
    return bond
