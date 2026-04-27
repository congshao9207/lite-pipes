from util.mysql_reader import sql_to_df
from mapping.tranformer import Transformer, get_answer, unstack_df, get_loan_balance
import numpy as np
import pandas as pd
import datetime


class T00005(Transformer):
    """
    调查问卷抵押物规则指标清洗，每个抵押物循环调用
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            "collateral_age": 0,
            "collateral_transaction_time": "",
            "collateral_mortgage_time": "",
            "collateral_first_loan": "",
            "collateral_first_mortgagee": "",
            "collateral_build_area": 100
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _collateral_info(self, num):
        df = self._basic_df()
        if df is not None and df.shape[0] > 0:
            # 抵押担保i抵押证号
            question_no = num + '_DYDB_CollateralNo'
            if df[df['question_no'] == question_no].shape[0] > 0:
                cus_no = df[df['question_no'] == question_no]['answer_content'].tolist()[0]
                if pd.notna(cus_no) and cus_no != "":
                    # 房龄
                    now = datetime.datetime.now()
                    collateral_age = now.year - int(get_answer(df, num + '_DYDB_CollateralHouseBuildYear'))
                    self.variables['collateral_age'] = collateral_age

                    # 抵押物过户时间
                    collateral_transaction_time = df[
                        df['question_no'] == num + '_DYDB_CollateralAlreadyTransferTime'][
                        'answer_content'].to_list()[0]
                    self.variables['collateral_transaction_time'] = collateral_transaction_time

                    # 抵押物按揭还款时间
                    collateral_mortgage_time = df[
                        df['question_no'] == num + '_DYDB_CollateralOneHockAlreadyRepaymentTime'][
                        'answer_content'].to_list()[0]
                    self.variables['collateral_mortgage_time'] = collateral_mortgage_time

                    # 一抵抵押贷款类型
                    collateral_first_loan = df[
                        df['question_no'] == num + '_DYDB_CollateralOneHockType'][
                        'answer_content'].to_list()[0]
                    self.variables['collateral_first_loan'] = collateral_first_loan

                    # 一抵抵押权人类型
                    collateral_first_mortgagee = df[
                        df['question_no'] == num + '_DYDB_CollateralOneHockPerson'][
                        'answer_content'].to_list()[0]
                    self.variables['collateral_first_mortgagee'] = collateral_first_mortgagee

                    # 抵押物建筑面积
                    collateral_build_area = get_answer(df, num + '_DYDB_CollateralBuildArea')
                    self.variables['collateral_build_area'] = collateral_build_area

    def transform(self):
        collateralno = self.user_name
        df = self._basic_df()
        # 根据collateralno查询当前抵押物编号
        collateral_name = df[df['answer_content'] == collateralno]['question_no'].to_list()
        if len(collateral_name) > 0:
            if "C1" in collateral_name[0]:
                self._collateral_info("C1")
            elif "C2" in collateral_name[0]:
                self._collateral_info("C2")
            elif "C3" in collateral_name[0]:
                self._collateral_info("C3")
