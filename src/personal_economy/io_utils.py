import pathlib

import numpy as np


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
