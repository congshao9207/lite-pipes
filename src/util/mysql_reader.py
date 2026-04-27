# -*- coding: utf-8 -*-
import re
import pandas as pd
from sqlalchemy import create_engine

from config import GEARS_DB,DEFENSOR_DB

DB_URI = 'mysql+pymysql://%(user)s:%(pw)s@%(host)s:%(port)s/%(db)s' % GEARS_DB

__DB_ENGINE = create_engine(DB_URI, pool_size=10, max_overflow=10, encoding="utf8")

DB_URI_FOR_DEFENSOR = 'mysql+pymysql://%(user)s:%(pw)s@%(host)s:%(port)s/%(db)s' % DEFENSOR_DB
__DB_ENGINE_DEFENSOR = create_engine(DB_URI_FOR_DEFENSOR, pool_size=10, max_overflow=10, encoding="utf8")

def sql_to_df(sql, index_col=None, coerce_float=True, params=None,
              parse_dates=None, columns=None, chunksize=None, db="sunstreaker"):
    sql_dm = re.sub('"', "'", sql)
    params_dm = params
    if params_dm and type(params_dm) == dict:
        sql_dm = convert_to_sql(sql_dm, params_dm)

    db_engine = __DB_ENGINE
    if db == 'defensor':
        db_engine = __DB_ENGINE_DEFENSOR

    df = pd.read_sql(sql_dm, con=db_engine, index_col=index_col, coerce_float=coerce_float, params=params_dm,
                     parse_dates=parse_dates, columns=columns, chunksize=chunksize)

    df.columns = df.columns.str.lower()
    return df



def sql_insert(sql, index_col=None, coerce_float=True, params=None,
               parse_dates=None, columns=None, chunksize=None):
    return __DB_ENGINE.execute(sql)

def convert_to_sql(sql, params):
    sql_dm = re.sub('"', "'", sql)
    params_dm = params
    if params_dm and type(params_dm) == dict:
        scb = SqlMatchCallBack(params_dm)
        sql_dm = re.sub("\\%\\(([\\w]+)\\)s", scb.call_back, sql_dm)

    return sql_dm


class SqlMatchCallBack(object):
    def __init__(self, params):
        self.params = params
        self.index = 0

    def call_back(self, match):
        param_name = match.group(1)
        param_value = self.params.get(param_name)
        if not param_value:
            raise Exception("param length invalid.")

        if type(param_value) == int:
            return str(param_value)
        elif type(param_value) == str:
            return "'" + param_value + "'"
        elif type(param_value) == list:
            p = ",".join([str(x) if type(x) == int else "'" + str(x) + "'" for x in param_value])
            return '(' + p + ")"
        else:
            return str(param_value)

