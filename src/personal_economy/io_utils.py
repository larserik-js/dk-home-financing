import pathlib

import numpy as np
import yaml


class DirsFiles:
    data_dir = pathlib.Path(__file__).parent.parent.parent / 'data'


def get_urls_by_company(input_path):
    urls_by_company = np.loadtxt(fname=input_path, dtype=str, delimiter=',')
    return urls_by_company


def _read_yaml(yaml_file):
    with open(yaml_file, 'r') as f:
        file_contents = yaml.safe_load(f)
    return file_contents


def get_diversification_weights_from_yaml(yaml_file):
    weights = _read_yaml(yaml_file)
    return weights


def get_bond_cfg_from_yaml(yaml_file):
    bond = _read_yaml(yaml_file)
    return bond
