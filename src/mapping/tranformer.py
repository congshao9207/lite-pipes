# -*- coding: utf-8 -*-
import json
import re
from abc import ABCMeta, abstractmethod
import ast
import jsonpath
import numpy
import numpy as np
import pandas as pd
from util.mysql_reader import sql_to_df
from util.common_util import format_timestamp


def fix_cannot_to_json(variables):
    for key, value in variables.items():
        if type(value) == numpy.int64:
            variables[key] = int(value)
        elif type(value) == numpy.float64:
            variables[key] = round(value, 2)
        elif type(value) == pd.Timestamp:
            variables[key] = format_timestamp(value)


def subtract_datetime_col(df, col_name1, col_name2, time_unit='M'):
    """
    计算两列时间差, 按天， 周，月或者年。
    :param df:
    :param col_name1:
    :param col_name2:
    :param time_unit: 时间差的单位 D 天, W 周, M 月, Y 年
    :return:
    """
    cols = df.columns
    if col_name1 in cols and col_name2 in cols:
        sub_name = col_name1 + '_' + col_name2 + time_unit
        df[col_name1] = pd.to_datetime(df[col_name1])
        df[col_name2] = pd.to_datetime(df[col_name2])
        df[sub_name] = df[col_name1] - df[col_name2]
        df[sub_name] = df[sub_name] / np.timedelta64(1, time_unit)
        return sub_name
    else:
        return None


def parse_json_count_sum(data, expr):
    """
    解析json，获取json path里对应的值，然后求和
    :param data:
    :param expr:
    :return:
    """
    json_path_obj = jsonpath.jsonpath(json.loads(data), expr)
    result = 0
    for c in json_path_obj:
        result += int(c)
    return result


def get_answer(df, question_no):
    temp_df = df[df['question_no'] == question_no]
    res = 0
    if temp_df.shape[0] > 0:
        res = temp_df['answer_content'].apply(
            lambda x: float(x) if pd.notna(x) and re.search(r'\d+\.?\d*', x) else 0).sum()
    return res

def get_loan_balance(df,key1,key2):
    temp_df = df[(df['question_no']==key1) & (df['answer_content']!='车贷') & (df['answer_content']!='房贷')]
    res = 0
    if temp_df.shape[0]>0:
        row_num_list = temp_df['row_num'].tolist()
        temp_df1 = df[(df['question_no'] == key2) & (df['row_num'].isin(row_num_list))]
        if temp_df1.shape[0]>0:
            res = temp_df1['answer_content'].apply(
            lambda x: float(x) if pd.notna(x) and re.search(r'\d+\.?\d*', x) else 0).sum()

    return res


def unstack_df(df, col_column, value_column, index_column):
    res_df = pd.DataFrame(index=df[index_column].unique().tolist())
    col_list = df[col_column].unique().tolist()
    for col in col_list:
        temp_df = df[df[col_column] == col]
        temp_df = pd.DataFrame(index=temp_df[index_column].tolist(), columns=[col], data=temp_df[value_column].tolist())
        res_df = pd.merge(res_df, temp_df, how='left', left_index=True, right_index=True)
    return res_df


# 判断问题编号是否存在
def if_question_exist(df, question_no):
    if question_no in df['question_no'].to_list():
        return True
    else:
        return False


def check_fundratio(app_no,cus_no):
    '''
    # 业务相关持股比例（工商数据）
    '''
    sql1 = ''' 
                SELECT report_req_no FROM risk_report_record 
                WHERE cus_no = %(cus_no)s and product_code = '04002' 
                and out_apply_no = %(app_no)s order by id desc limit 1
                '''
    df1 = sql_to_df(sql1, params={"app_no": app_no, "cus_no": cus_no})
    if df1.shape[0] == 0:
        return pd.DataFrame()
    report_req_no = df1['report_req_no'].to_list()[0]
    sql = '''
    SELECT report_req_no,created_date,
        resp
        FROM biz_strategy_request
        WHERE report_req_no IN (
        SELECT report_req_no FROM report_request WHERE product_code='04002' 
        and report_req_no = %(report_req_no)s 
        AND request_status='DONE' 
        and OUT_APPLY_NO=%(app_no)s
        )
        AND product_code = '04002'
        AND data_type = 'STRATEGY_RESULT'
        order by created_date desc limit 1
    '''
    basic_share_df = sql_to_df(sql, params={'app_no': app_no, 'report_req_no': report_req_no}, db='defensor')
    if basic_share_df.empty:
        return pd.DataFrame()
    else:
        basic_share_df['basic_share_ent_name']=jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_ent_name") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_ent_name")!=False else None
        basic_share_df[ 'basic_share_funded_ratio'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_funded_ratio") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_funded_ratio")!= False else None
        basic_share_df[ 'basic_share_holder_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_holder_name") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_holder_name")!=False else None

    data={
        'basic_share_ent_name': ast.literal_eval(str(basic_share_df['basic_share_ent_name'][0])),
        'basic_share_funded_ratio': ast.literal_eval(str(basic_share_df['basic_share_funded_ratio'][0])),
        'basic_share_holder_name': ast.literal_eval(str(basic_share_df['basic_share_holder_name'][0])),
    }
    basic_share_df = pd.DataFrame(data)
    return basic_share_df

def check_fundratio1(app_no):
    '''
    # 业务相关持股比例（工商数据）
    '''
    sql1 = '''
                    SELECT report_req_no
                        FROM risk_report_record
                        WHERE product_code = '04002'
                        and request_status = 'DONE'
                        and out_apply_no = %(app_no)s
                        order by id desc limit 1
                    '''
    df1 = sql_to_df(sql1, params={"app_no": app_no})
    if len(df1) > 0:
        report_req_no = df1['report_req_no'].to_list()[0]
        sql2 = '''
                SELECT resp
                    FROM biz_strategy_request
                    WHERE report_req_no = %(report_req_no)s
                    AND product_code = '04002'
                    AND data_type = 'STRATEGY_RESULT'
                    order by id desc limit 1
                '''
        basic_share_df = sql_to_df(sql2, params={"report_req_no": report_req_no}, db='defensor')
        if basic_share_df.shape[0]>0:
            basic_share_df['basic_share_ent_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),"$.commonDetail.basic.basic_share_ent_name") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_ent_name") != False else None
            basic_share_df['basic_share_funded_ratio'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),"$.commonDetail.basic.basic_share_funded_ratio") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_funded_ratio") != False else None
            basic_share_df['basic_share_holder_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),"$.commonDetail.basic.basic_share_holder_name") if jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_holder_name") != False else None
            basic_share_df = pd.DataFrame({'basic_share_ent_name': basic_share_df['basic_share_ent_name'][0],
                                           'basic_share_funded_ratio': basic_share_df['basic_share_funded_ratio'][0],
                                           'basic_share_holder_name': basic_share_df['basic_share_holder_name'][0]})
            return basic_share_df
        else:
            return pd.DataFrame(columns=['basic_share_ent_name','basic_share_funded_ratio','basic_share_holder_name'])


class Transformer(object):
    __metaclass__ = ABCMeta

    def __init__(self) -> None:
        super().__init__()
        self.id_card_no = None
        self.user_name = None
        self.phone = None
        self.user_type = None
        self.base_type = None
        self.variables = {}
        self.out_decision_code = {}
        self.df_client = None
        self.origin_data = None
        self.cached_data = None
        self.full_msg = None
        self.survey_no = None
        self.marriage_status = None
        self.loan_create_date=None

    def run(self, user_name=None, id_card_no=None, phone=None, user_type=None, base_type=None, origin_data=None, cached_data=None, full_msg=None) -> dict:
        self.input(id_card_no, phone, user_name, user_type, base_type, origin_data, cached_data, full_msg)
        self.transform()
        return {
            "variables": self.variables,
            "out_decision_code": self.out_decision_code
        }

    def input(self, id_card_no, phone, user_name, user_type=None, base_type=None, origin_data=None, cached_data=None, full_msg=None):
        self.id_card_no = id_card_no
        self.user_name = user_name
        self.phone = phone
        self.user_type = user_type
        self.base_type = base_type
        self.origin_data = origin_data
        self.cached_data = cached_data
        if not self.full_msg:
            self.full_msg = full_msg
        self._find_survey_no(full_msg)
        if "loan_create_date" in origin_data:
            self.loan_create_date = origin_data.get("loan_create_date")

    def _find_survey_no(self, full_msg):
        if not full_msg:
            return
        query_data = self.full_msg.get('queryData')
        if query_data is None:
            strategy_param = self.full_msg.get("strategyParam")
            if strategy_param:
                query_data = strategy_param.get("queryData")
        if query_data:
            for data in query_data:
                rel = data.get('relation')
                if rel == 'MAIN':
                    self.marriage_status = data.get("maritalStatus")
                    self.survey_no = data.get('surveyNo')
                    break
            for data in query_data:
                if "mainBusiness" in data.keys():
                    main_business = data.get("mainBusiness")
                    if main_business == 1:
                        self.fundratio = data.get("fundratio")
                        break

    @abstractmethod
    def transform(self):
        """
        变量转换方法
        :return:
        """
        pass


