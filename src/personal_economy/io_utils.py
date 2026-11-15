import pickle

import numpy as np
import pandas as pd
import yaml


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
