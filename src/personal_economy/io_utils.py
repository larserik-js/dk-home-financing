import pathlib

import numpy as np
import yaml


class DirsFiles:
    data_dir = pathlib.Path(__file__).parent.parent.parent / 'data'
    company_urls = data_dir / 'company_urls.txt'


class ReadTxt:
    def __init__(self, fname_):
        self.fname = fname_

    def get_data(self):
        data = np.loadtxt(
            fname = self.fname,
            dtype = str, 
            delimiter = ',',
        )

        return data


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
