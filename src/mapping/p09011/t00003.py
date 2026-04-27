import datetime
import json
import jsonpath

import numpy as np
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio
from util.mysql_reader import sql_to_df


class T00003(Transformer):
    """
    申请评分卡指标清洗，只跑一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            # 申请评分卡
            "main_age": 0,  # 年龄
            "marriage_status": '',  # 婚姻状态
            "household_labor_count": 0,  # 家庭劳动力人口数
            "education_level": '',  # 文化程度
            "years_of_experience": 0,  # 从业年限
            "health_status": '',  # 健康状况
            "avg_credit_loan_amt_excl_car_house": 0,  # 信用类贷款平均授信金额（万元）（剔除车贷、房贷）
            "credit_loan_count_excl_car_house": 0,  # 信用类贷款在贷家数（剔除车贷、房贷）
            "total_credit_used_rate": 0,  # 贷记卡总透支率
            "loan_credit_overdue_count_2y": 0,  # 近2年内贷款、贷记卡总逾期次数（加和）
            "loan_credit_inquiry_count_3m": 0,  # 近3个月贷款审批+贷记卡审批查询次数
            "house_loan": 0,  # 征信按揭授信额度
            "deposit_amt_6m": 0,  # 货币资金金额
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _apply_score_card(self):
        # 年龄
        now = datetime.now()
        age = now.year - int(self.id_card_no[6:10])
        if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
            age -= 1
        self.variables['main_age'] = age

        # 婚姻状态
        marriage_status = self.marriage_status
        if marriage_status in ['20', '21', '22', '23']:
            self.variables['marriage_status'] = "MARRIED"
        elif marriage_status == '10':
            self.variables['marriage_status'] = "UNMARRIED"
        elif marriage_status == '40':
            self.variables['marriage_status'] = "DIVORCE"
        elif marriage_status == '30':
            self.variables['marriage_status'] = "WIDOWHOOD"
        else:
            self.variables["marriage_status"] = "UNKNOWN"

        df=self._basic_df()
        # 家庭劳动力人口数
        self.variables['household_labor_count']=df[df['question_no']=='JTQK_FamilySize']['answer_content'].tolist()[0]
        # 文化程度
        self.variables['education_level'] = df[df['question_no'] == 'JTQK_EducationalLevel']['answer_content'].tolist()[0]
        # 从业年限
        self.variables['years_of_experience'] = df[df['question_no'] == 'DKGK_OperateLimit']['answer_content'].tolist()[0]
        # 健康状况
        self.variables['health_status'] = df[df['question_no'] == 'JTQK_HealthStatus']['answer_content'].tolist()[0]

        #货币资金金额
        deposit_amt_6m = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg')

        self.variables['deposit_amt_6m'] = deposit_amt_6m


    def _credit_var(self):
        sql = '''
                SELECT id,
                    resp
                    FROM biz_strategy_request
                    WHERE report_req_no IN (
                    SELECT report_req_no FROM report_request WHERE product_code='07001' 
                    AND out_apply_no = %(app_no)s AND request_status='DONE' 
                    )
                    AND product_code = '07001'
                    AND data_type = 'STRATEGY_RESULT'
                    order by id desc limit 1
            '''
        df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']},
                       db='defensor')  # 查询到个人的征信指标
        if len(df) > 0:
            df['idno'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.idno")
            df['name'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.name")
            df['avg_credit_loan_amt_excl_car_house'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                  "$.subject[0].queryData.strategyInputVariables.avg_credit_loan_amt_excl_car_house")
            df['credit_loan_count_excl_car_house'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                  "$.subject[0].queryData.strategyInputVariables.credit_loan_count_excl_car_house")
            df['total_credit_used_rate'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                  "$.subject[0].queryData.strategyInputVariables.total_credit_used_rate")
            df['loan_credit_overdue_count_2y'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                  "$.subject[0].queryData.strategyInputVariables.loan_credit_overdue_count_2y")
            df['loan_credit_overdue_count_2y'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                   "$.subject[0].queryData.strategyInputVariables.loan_credit_overdue_count_2y")
            df['house_loan'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                   "$.subject[0].queryData.strategyInputVariables.house_loan")
            df=df[df['name']==self.user_name]
            if len(df)>0:
                df = df.drop_duplicates(subset=['idno'], keep='last')
                df['total_credit_used_rate'] = df['total_credit_used_rate'].apply(
                    lambda x: float(x.split('%')[0]) / 100 if (x is not None or x != '') and x != 0 else 0)
                for index,value in df.iloc[0,2:].items():
                    if index in ['avg_credit_loan_amt_excl_car_house','credit_loan_count_excl_car_house','house_loan']:
                        self.variables[index]=value/10000
                    else:
                        self.variables[index] = value


    def transform(self):
        self._credit_var()
