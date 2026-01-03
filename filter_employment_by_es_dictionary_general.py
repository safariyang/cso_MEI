#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Filter North_America_Individual_Profile_Employment.dta using only the General sheet
from ES-dictionary.xlsx, matching rolename and fulltextdescription.
"""

import os
import re
import pandas as pd

EXCEL_PATH = '/Users/safari/Downloads/test/boardEx/ES_dictionary/global-es-disclosure-main/data/ES-dictionary.xlsx'
DTA_PATH = '/Users/safari/Downloads/test/boardEx/North_America_Individual_Profile_Employment.dta'
OUT_CSV = '/Users/safari/Downloads/test/boardEx/North_America_Individual_Profile_Employment_ES_filtered_general.csv'

CHUNKSIZE = 50000
FUZZY_MATCH = True
MIN_PREFIX_LEN = 4


def find_general_sheet(excel_path):
    xl = pd.ExcelFile(excel_path)
    for sheet in xl.sheet_names:
        if sheet.strip().lower() == 'general':
            return sheet
    raise ValueError('General sheet not found in ES-dictionary.xlsx')


def load_keywords_from_general(excel_path):
    sheet = find_general_sheet(excel_path)
    df = pd.read_excel(excel_path, sheet_name=sheet, header=None)
    col = df.iloc[:, 0].dropna().astype(str)
    keywords = [w.strip().lower() for w in col if w and str(w).strip()]
    keywords = list(dict.fromkeys(keywords))

    keywords_by_len = {}
    max_len = 1
    for kw in keywords:
        parts = kw.split('_')
        l = len(parts)
        max_len = max(max_len, l)
        keywords_by_len.setdefault(l, set()).add(kw)
    return keywords_by_len, max_len


_token_re = re.compile(r"[a-z0-9]+")


def normalize(text):
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return []
    return _token_re.findall(str(text).lower())


def has_keyword(text, keywords_by_len, max_len):
    tokens = normalize(text)
    if not tokens:
        return False
    n = len(tokens)
    for i in range(n):
        if 1 in keywords_by_len:
            if FUZZY_MATCH:
                for kw in keywords_by_len[1]:
                    if len(kw) >= MIN_PREFIX_LEN and tokens[i].startswith(kw):
                        return True
            else:
                if tokens[i] in keywords_by_len[1]:
                    return True
        gram = tokens[i]
        for l in range(2, max_len + 1):
            if i + l > n:
                break
            gram = gram + '_' + tokens[i + l - 1]
            if l in keywords_by_len:
                if FUZZY_MATCH:
                    parts = gram.split('_')
                    for kw in keywords_by_len[l]:
                        kw_parts = kw.split('_')
                        if all(len(k) >= MIN_PREFIX_LEN and p.startswith(k) for p, k in zip(parts, kw_parts)):
                            return True
                else:
                    if gram in keywords_by_len[l]:
                        return True
    return False


def main():
    if not os.path.exists(EXCEL_PATH):
        raise FileNotFoundError(EXCEL_PATH)
    if not os.path.exists(DTA_PATH):
        raise FileNotFoundError(DTA_PATH)

    keywords_by_len, max_len = load_keywords_from_general(EXCEL_PATH)
    reader = pd.read_stata(DTA_PATH, chunksize=CHUNKSIZE)

    first = True
    for chunk in reader:
        mask = (
            chunk['rolename'].apply(lambda x: has_keyword(x, keywords_by_len, max_len)) |
            chunk['fulltextdescription'].apply(lambda x: has_keyword(x, keywords_by_len, max_len))
        )
        filtered = chunk[mask]
        if filtered.empty:
            continue
        filtered.to_csv(OUT_CSV, mode='w' if first else 'a', header=first, index=False)
        first = False

    print(f'Filtered rows written to: {OUT_CSV}')


if __name__ == '__main__':
    main()
