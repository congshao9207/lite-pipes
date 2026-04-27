import datetime
import json
from datetime import datetime

import jsonpath
import numpy as np
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio, check_fundratio1
from util.mysql_reader import sql_to_df


class T00003(Transformer):
    """
    额度模型指标，仅清洗一次
    """

    def __init__(self):
        super().__init__()
        self.df = None
        self.dic_df = None
        self.variables = {
            "profit_end_month": 0,  #
            "weight_year_sale_amt": 0,  #
            "this_year_sale_amt": 0,  #
            "last_year_sale_amt": 0,  #
            "before_last_year_sale_amt": 0,  #
            "net_profit": 0,  #
            "this_year_net_profit": 0,  #
            "last_year_net_profit": 0,  #
            "before_last_net_profit": 0,  #
            "real_estate_net_worth": 0,  #
            "real_estate_prop": 0,  #
            "asset_debt_ratio": 0,  #
            "interest_daily_amt": 0,  #
            "invest_amt": 0,  #
            "invested_capital": 0,  #
            "invest_bonus": 0,  #
            "main_age": 0,  #
            "net_asset_amt": 0,  #
            "loan_non_mortage_car_balance": 0,  #
            "fixed_term_deposit_balance": 0,
            "can_credit": 0,

            # 定价模型相关指标
            "credit_product": '',  # 信贷产品
            "total_real_estate_value_collateral": 0,  # 借款人、配偶、纳入担保公司、道义担保人、体外担保人的不动产净值合计
            "debt_to_asset_ratio": 0,  # 资产负债率
            "loan_to_deposit_ratio": 0,  # 存贷比
            "layer_screening_blocked": 'A',  # 湛泸分层初筛拦截
            "credit_check_blocked": 'A',  # 征信拦截
            "guar_real_estate_value_collateral": 0,  # 担保人不动产净值

            "overall_interest_left": 0.09,
            "overall_interest_right": 0.11,
            "suggested_interest": 0.08,
            "provincial_guar_label": 1,
            "loan_period_fixed": 24,

            "profit_amt": 0,
            "sale_amt": 0,
            "end_month": 0,

            # 抵押担保相关指标
            "credit_loan_overdue_2y_cnt": 0,
            "marriage_status": "MARRIED",
            "is_mortgage_loan":0  #是否为抵押业务
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _interest_rate_model(self):
        '''
            定价模型：
            信贷产品:是否存在担保，是否存在抵押，都为0则是信用
            （借款人、配偶、纳入担保公司、道义担保人、体外担保人的不动产净值合计）：复用借款人的不动产净值，再加上保证人的不动产净值
            资产负债率：复用_asset_var中asset_debt_ratio
            存贷比：复用近6个月日均（资产项）、申请金额（入参）
            湛泸分层初筛评级:# 借款主体的初筛风险拦截结果，需要返回A、M、D
            湛泸征信评级:个人征信、企业征信、融合征信的拦截结果，需要返回A、M、D
            分行机构:入参
        '''
        df = self.df.copy()
        # 不动产净值
        guar_real_estate_value_collateral = 0
        # 保证人的字段名称前缀,遍历加和
        for num in ['T1', 'T2', 'T3', 'T4', 'T5']:
            temp_df = df[df['question_no'].str.startswith(num)]
            if temp_df.empty:
                continue
            temp_2_df = temp_df[temp_df['question_no'] == num + '_BZRBF_GuarantorType']
            guarantor_type = temp_2_df.iloc[0]['answer_content']
            temp_real_estate_value = self._real_estate_net_worth(temp_df, num, guarantor_type)
            guar_real_estate_value_collateral += temp_real_estate_value
        self.variables['guar_real_estate_value_collateral'] = guar_real_estate_value_collateral
        # 所有借款人+担保人不动产净值
        self.variables['total_real_estate_value_collateral'] = self.variables['real_estate_net_worth'] + \
                                                               self.variables['guar_real_estate_value_collateral']

        # 存贷比
        out_apply_no = self.full_msg['strategyParam']['operaNo']  # 业务申请号
        apply_amt = self.full_msg['strategyParam']['queryData'][0]['applyAmo']
        deposit_amt_6m = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, 'QYZCFL_JYXLDZCHBZJ_HalfYearDayAvg')
        # 若资产项中无货币资金，取流水解析中的结息日均
        if deposit_amt_6m == 0:
            deposit_amt_6m = get_answer(df, 'JKR_KJXLSXX_SettleInterestDayAvgDeposit')
        self.variables['deposit_amt_6m'] = deposit_amt_6m
        self.variables['loan_to_deposit_ratio'] = self.variables['deposit_amt_6m'] / apply_amt if apply_amt > 0 else 0
        # 判断借款人分层初筛报告是否有橙色预警, 拦截：04002，报告：03002
        chushai_final_result = "A"
        sql_risk = '''
                            select final_result from risk_report_record 
                            where product_code = '03002' and request_status='DONE' 
                            and out_apply_no = %(out_apply_no)s and relation = 'MAIN' order by id desc limit 1
                        '''
        df_risk = sql_to_df(sql=sql_risk, params={"out_apply_no": out_apply_no})
        if not df_risk.empty:
            chushai_final_result = df_risk['final_result'].tolist()[0]
            # 初筛拦截结果
            self.variables['layer_screening_blocked'] = chushai_final_result

        # 判断借款人征信报告是否有橙色预警，个人征信,企业征信、融合征信 拦截：'07002','07004' 报告：'07001','07003','07009'
        per_credit_final_result = 'A'
        sql_credit = '''
                            select final_result,cus_no from risk_report_record where product_code in ('07001','07003','07009')  and request_status='DONE' and out_apply_no = %(out_apply_no)s and relation_desc!='担保人' 
                        '''
        df_credit = sql_to_df(sql=sql_credit, params={"out_apply_no": out_apply_no})

        cus_no_list = []
        for item in self.full_msg['strategyParam']['queryData']:
            if item['relation'] in (['MAIN', 'SPOUSE', 'CO_BORROWER']):
                cus_no_list.append(item['cusNo'])
        if cus_no_list != []:
            df_credit = df_credit[df_credit['cus_no'].isin(cus_no_list)]
        if not df_credit.empty:
            per_credit_final_result = df_credit['final_result'].tolist()
            self.variables[
                'credit_check_blocked'] = 'D' if 'D' in per_credit_final_result else 'M' if 'M' in per_credit_final_result else 'A'

    def _real_estate_net_worth(self, df, num, guarantor_type):
        # 不动产净值 个人房产+企业房产+企业土地+企业厂房,考虑所占比例和持股份额
        guar_real_estate_net_worth = 0
        if guarantor_type == '经营性体外保证人':
            # 个人房产
            if if_question_exist(df, num + '_JYXTWBZR_PERSON_GDZCFC_Owner'):
                temp_df = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_GDZCFC_Owner',
                                                     num + '_JYXTWBZR_PERSON_GDZCFC_Ratio',
                                                     num + '_JYXTWBZR_PERSON_GDZCFC_NetValue'])]
                temp_df1 = unstack_df(temp_df, 'question_no', 'answer_content', 'row_num')
                temp_df1['value'] = temp_df1[num + '_JYXTWBZR_PERSON_GDZCFC_Ratio'].astype(float) * temp_df1[
                    num + "_JYXTWBZR_PERSON_GDZCFC_NetValue"].astype(float)
                guar_real_estate_net_worth += temp_df1['value'].sum()
            # 企业不动产
            temp_1_df = pd.DataFrame()
            temp_2_df = pd.DataFrame()
            temp_3_df = pd.DataFrame()
            if if_question_exist(df, num + '_JYXTWBZR_COMPANY_GDZCFC_Owner'):
                temp_1_df = unstack_df(df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCFC_Owner',
                                                                  num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio',
                                                                  num + '_JYXTWBZR_COMPANY_GDZCFC_NetValue'])],
                                       'question_no',
                                       'answer_content', 'row_num')
            if if_question_exist(df, num + '_JYXTWBZR_COMPANY_GDZCTD_Owner'):
                temp_2_df = unstack_df(df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCTD_Owner',
                                                                  num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio',
                                                                  num + '_JYXTWBZR_COMPANY_GDZCTD_NetValue'])],
                                       'question_no',
                                       'answer_content', 'row_num')
            if if_question_exist(df, num + '_JYXTWBZR_COMPANY_GDZCCF_Owner'):
                temp_3_df = unstack_df(df[df['question_no'].isin(
                    [num + '_JYXTWBZR_COMPANY_GDZCCF_Owner', num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio',
                     num + '_JYXTWBZR_COMPANY_GDZCCF_NetValue'])],
                                       'question_no', 'answer_content', 'row_num')
            app_no = self.full_msg['strategyParam']['operaNo']
            # basic_share_df = check_fundratio(app_no)  # 持股比例，由于录入信息不全，因此从工商获取持股比例
            cus_no = ''
            for item in self.full_msg['strategyParam']['queryData']:
                if item.get('surveyType') == num and item.get('guarantorRelEnum') == 'G0':
                    cus_no = item['cusNo']
            funderatio_query = get_answer(
                df, num + '_JYXTWBZR_JYXBZR_ShareholdingRatio') if if_question_exist(
                df, num + '_JYXTWBZR_JYXBZR_ShareholdingRatio') == True else 1
            # 保证人重叠导致cus_no获取问题的异常处理
            target_list = []
            for data in self.cached_data:
                name = data['name']
                target_list.append(name)
            basic_share_df = pd.DataFrame()
            if cus_no != '':
                basic_share_df = check_fundratio(app_no, cus_no)  # 持股比例，由于录入信息不全，因此从工商获取持股比例
            if not temp_1_df.empty:
                for index, row in temp_1_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[
                            num + '_JYXTWBZR_COMPANY_GDZCFC_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio']) * \
                                                  float(row[
                                                            num + '_JYXTWBZR_COMPANY_GDZCFC_NetValue']) * funderatio
            if not temp_2_df.empty:
                for index, row in temp_2_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[
                            num + '_JYXTWBZR_COMPANY_GDZCTD_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio']) * \
                                                  float(row[
                                                            num + '_JYXTWBZR_COMPANY_GDZCTD_NetValue']) * funderatio
            if not temp_3_df.empty:
                for index, row in temp_3_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[
                            num + '_JYXTWBZR_COMPANY_GDZCCF_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio']) * \
                                                  float(row[
                                                            num + '_JYXTWBZR_COMPANY_GDZCCF_NetValue']) * funderatio
        elif guarantor_type == '道义保证人':
            # 个人房产
            if if_question_exist(df, num + '_DYBZR_PERSON_GDZCFC_Owner'):
                temp_df = df[df['question_no'].isin([num + '_DYBZR_PERSON_GDZCFC_Owner',
                                                     num + '_DYBZR_PERSON_GDZCFC_Ratio',
                                                     num + '_DYBZR_PERSON_GDZCFC_NetValue'])]
                temp_df1 = unstack_df(temp_df, 'question_no', 'answer_content', 'row_num')
                temp_df1['value'] = temp_df1[num + '_DYBZR_PERSON_GDZCFC_Ratio'].astype(float) * temp_df1[
                    num + "_DYBZR_PERSON_GDZCFC_NetValue"].astype(float)
                guar_real_estate_net_worth += temp_df1['value'].sum()
            # 企业不动产
            temp_1_df = pd.DataFrame()
            temp_2_df = pd.DataFrame()
            temp_3_df = pd.DataFrame()
            if if_question_exist(df, num + '_DYBZR_COMPANY_GDZCFC_Owner'):
                temp_1_df = unstack_df(df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCFC_Owner',
                                                                  num + '_DYBZR_COMPANY_GDZCFC_Ratio',
                                                                  num + '_DYBZR_COMPANY_GDZCFC_NetValue'])],
                                       'question_no',
                                       'answer_content', 'row_num')
            if if_question_exist(df, num + '_DYBZR_COMPANY_GDZCTD_Owner'):
                temp_2_df = unstack_df(df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCTD_Owner',
                                                                  num + '_DYBZR_COMPANY_GDZCTD_Ratio',
                                                                  num + '_DYBZR_COMPANY_GDZCTD_NetValue'])],
                                       'question_no',
                                       'answer_content', 'row_num')
            if if_question_exist(df, num + '_DYBZR_COMPANY_GDZCCF_Owner'):
                temp_3_df = unstack_df(df[df['question_no'].isin(
                    [num + '_DYBZR_COMPANY_GDZCCF_Owner', num + '_DYBZR_COMPANY_GDZCCF_Ratio',
                     num + '_DYBZR_COMPANY_GDZCCF_NetValue'])],
                                       'question_no', 'answer_content', 'row_num')
            app_no = self.full_msg['strategyParam']['operaNo']
            # basic_share_df = check_fundratio(app_no)  # 持股比例，由于录入信息不全，因此从工商获取持股比例
            cus_no = ''
            for item in self.full_msg['strategyParam']['queryData']:
                if item.get('surveyType') == num and item.get('guarantorRelEnum') == 'G0':
                    cus_no = item['cusNo']
            funderatio_query = get_answer(
                df, num + '_DYBZR_ShareholdingRatio') if if_question_exist(
                df, num + '_DYBZR_ShareholdingRatio') == True else 1
            target_list = []
            for data in self.cached_data:
                name = data['name']
                target_list.append(name)
            basic_share_df = pd.DataFrame()
            if cus_no != '':
                basic_share_df = check_fundratio(app_no, cus_no)  # 持股比例，由于录入信息不全，因此从工商获取持股比例

            if not temp_1_df.empty:
                for index, row in temp_1_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_DYBZR_COMPANY_GDZCFC_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_DYBZR_COMPANY_GDZCFC_Ratio']) * float(row[
                        num + '_DYBZR_COMPANY_GDZCFC_NetValue']) * funderatio
            if not temp_2_df.empty:
                for index, row in temp_2_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_DYBZR_COMPANY_GDZCTD_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_DYBZR_COMPANY_GDZCTD_Ratio']) * float(row[
                        num + '_DYBZR_COMPANY_GDZCTD_NetValue']) * funderatio
            if not temp_3_df.empty:
                for index, row in temp_3_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_DYBZR_COMPANY_GDZCCF_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_DYBZR_COMPANY_GDZCCF_Ratio']) * float(row[
                        num + '_DYBZR_COMPANY_GDZCCF_NetValue']) * funderatio
        elif guarantor_type == '非经营性体外保证人':
            if if_question_exist(df, num + '_FJYXTWBZR_PERSON_GDZCFC_Owner'):
                temp_df = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_GDZCFC_Owner',
                                                     num + '_FJYXTWBZR_PERSON_GDZCFC_Ratio',
                                                     num + '_FJYXTWBZR_PERSON_GDZCFC_NetValue'])]
                temp_df1 = unstack_df(temp_df, 'question_no', 'answer_content', 'row_num')
                temp_df1['value'] = temp_df1[num + '_FJYXTWBZR_PERSON_GDZCFC_Ratio'].astype(float) * temp_df1[
                    num + "_FJYXTWBZR_PERSON_GDZCFC_NetValue"].astype(float)
                guar_real_estate_net_worth += temp_df1['value'].sum()
        else:
            pass
        self.variables['guar_real_estate_net_worth_' + num] = guar_real_estate_net_worth
        return guar_real_estate_net_worth

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        # 定价模型 ：信贷产品
        self.variables['credit_product'] = '微易贷（信用）' if dic_df.loc[0, 'exist_collateral'] == 0 and dic_df.loc[
            0, 'exist_guarantee'] == 0 else '微易贷（保证）'
        return dic_df

    def _check_open_year(self):
        '''
        # 业务相关持股比例（工商数据）
        '''
        sql1 = '''
                SELECT report_req_no
                    FROM risk_report_record
                    WHERE relation = 'MAIN'
                    and product_code = '03002'
                    and request_status = 'DONE'
                    and out_apply_no = %(app_no)s
                    order by id desc limit 1
                '''
        df1 = sql_to_df(sql1, params={"app_no": self.full_msg['strategyParam']['operaNo']})
        if len(df1) > 0:
            report_req_no = df1['report_req_no'].to_list()[0]
            sql2 = '''
            SELECT resp
                FROM biz_strategy_request
                WHERE report_req_no = %(report_req_no)s
                AND product_code = '03002'
                AND data_type = 'STRATEGY_RESULT'
                order by id desc limit 1
            '''
            openyear_df = sql_to_df(sql2, params={"report_req_no": report_req_no}, db='defensor')
            if len(openyear_df) > 0:
                openyear_df['open_year'] = jsonpath.jsonpath(
                    json.loads(openyear_df['resp'].to_list()[0]),
                    "$.subject[0].queryData.strategyInputVariables.open_year")
            else:
                openyear_df = pd.DataFrame()
        else:
            openyear_df = pd.DataFrame()
        return openyear_df

    def _credit_var_person(self):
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
        df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']}, db='defensor')  # 查询到个人的征信指标
        if len(df) > 0:
            df['idno'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.idno")
            df['name'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.name")
            df['unsettled_busLoan_org_avg_re_guar'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                        "$.subject[0].queryData.strategyInputVariables.unsettled_busLoan_org_avg_re_guar")
            df['unsettled_busLoan_agency_number_re_guar'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                              "$.subject[0].queryData.strategyInputVariables.unsettled_busLoan_agency_number_re_guar")
            df['house_loan'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                 "$.subject[0].queryData.strategyInputVariables.house_loan")
            df['unsettled_org_re_house_car_cnt'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                     "$.subject[0].queryData.strategyInputVariables.unsettled_org_re_house_car_cnt")
            df['loan_credit_query_3month_cnt'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                   "$.subject[0].queryData.strategyInputVariables.loan_credit_query_3month_cnt")
            df['total_credit_used_rate'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                             "$.subject[0].queryData.strategyInputVariables.total_credit_used_rate")
            df['credit_min_payed_number'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                              "$.subject[0].queryData.strategyInputVariables.credit_min_payed_number")
        else:
            df = pd.DataFrame({'id': [], 'idno': [], 'name': [], 'unsettled_busLoan_org_avg_re_guar': [],
                               'unsettled_busLoan_agency_number_re_guar': [],
                               'house_loan': [], 'unsettled_org_re_house_car_cnt': [],
                               'loan_credit_query_3month_cnt': [], 'total_credit_used_rate': [],
                               'credit_min_payed_number': []})
        return df

    def _credit_var_person1(self):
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
                                order by id desc
                        '''
        df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']}, db='defensor')  # 查询到个人的征信指标
        if len(df) > 0:
            for index, row in df.iterrows():
                raw_data = row['resp']
                resp = json.loads(raw_data)
                idno = jsonpath.jsonpath(resp, "$.subject[0].queryData.idno")
                name = jsonpath.jsonpath(resp, "$.subject[0].queryData.name")
                unsettled_busLoan_org_avg_re_guar = jsonpath.jsonpath(resp,
                                                                      "$.subject[0].queryData.strategyInputVariables.unsettled_busLoan_org_avg_re_guar")
                unsettled_busLoan_agency_number_re_guar = jsonpath.jsonpath(resp,
                                                                            "$.subject[0].queryData.strategyInputVariables.unsettled_busLoan_agency_number_re_guar")
                house_loan = jsonpath.jsonpath(resp, "$.subject[0].queryData.strategyInputVariables.house_loan")
                unsettled_org_re_house_car_cnt = jsonpath.jsonpath(resp,
                                                                   "$.subject[0].queryData.strategyInputVariables.unsettled_org_re_house_car_cnt")
                loan_credit_query_3month_cnt = jsonpath.jsonpath(resp,
                                                                 "$.subject[0].queryData.strategyInputVariables.loan_credit_query_3month_cnt")
                total_credit_used_rate = jsonpath.jsonpath(resp,
                                                           "$.subject[0].queryData.strategyInputVariables.total_credit_used_rate")
                credit_min_payed_number = jsonpath.jsonpath(resp,
                                                            "$.subject[0].queryData.strategyInputVariables.credit_min_payed_number")
                df.loc[index, 'idno'] = idno
                df.loc[index, 'name'] = name
                df.loc[index, 'unsettled_busLoan_org_avg_re_guar'] = unsettled_busLoan_org_avg_re_guar
                df.loc[index, 'unsettled_busLoan_agency_number_re_guar'] = unsettled_busLoan_agency_number_re_guar
                df.loc[index, 'house_loan'] = house_loan
                df.loc[index, 'unsettled_org_re_house_car_cnt'] = unsettled_org_re_house_car_cnt
                df.loc[index, 'loan_credit_query_3month_cnt'] = loan_credit_query_3month_cnt
                df.loc[index, 'total_credit_used_rate'] = total_credit_used_rate
                df.loc[index, 'credit_min_payed_number'] = credit_min_payed_number
        else:
            df = pd.DataFrame({'id': [], 'idno': [], 'name': [], 'unsettled_busLoan_org_avg_re_guar': [],
                               'unsettled_busLoan_agency_number_re_guar': [],
                               'house_loan': [], 'unsettled_org_re_house_car_cnt': [],
                               'loan_credit_query_3month_cnt': [], 'total_credit_used_rate': [],
                               'credit_min_payed_number': []})
        return df

    def _model_info(self):
        df = self._basic_df()
        dic_df = self._dic_df()
        year_df = self._check_open_year()
        lst_spouse_name = df[(df['question_no'] == 'JKR_GLXZ_SpouseName') & (df['answer_content'] != '')][
            'answer_content'].to_list()
        self.variables['has_spouse'] = 1 if len(lst_spouse_name) > 0 else 0
        industry = dic_df['template_no'].to_list()[0]
        if_com_apply = df[(df['question_no'] == 'DKGK_MainEnterprise') & (df['answer_content'] != '')][
            'answer_content'].to_list()
        fundratio = get_answer(df, 'JYLS_MainAndSpouseShareholdingRatio') if len(if_com_apply) > 0 else 1
        if df is not None and df.shape[0] > 0:
            # 问卷创建月
            profit_end_month = datetime.strptime(self.loan_create_date, '%Y-%m-%d').month
            self.variables['profit_end_month'] = profit_end_month

            # 营业额
            sale_amt = 0
            flexible_cost = 0
            if industry == 'X_TRADE' or industry == 'X_TRADE_V2':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_MSMC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_MSMC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(
                            sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_IDC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_IDC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(
                            sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v6 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') if get_answer(df,
                                                                                                                    'JYLR_NetProfit') > 0 else 0
                sale_amt_v7 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') if get_answer(df,
                                                                                                                  'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v8 = (get_answer(df, 'QYZCFL_JYXLDZCCH_StockValue') /
                               get_answer(df, 'QYZCFL_JYXLDZCCH_TurnoverDays')) * 365 / \
                              (get_answer(df, 'XSEJCBXX_StockCost') / get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')) \
                    if get_answer(
                    df, 'QYZCFL_JYXLDZCCH_TurnoverDays') > 0 and get_answer(
                    df, 'XSEJCBXX_TOneYearSalesVolume') > 0 and get_answer(
                    df, 'XSEJCBXX_StockCost') > 0 else 0
                # sale_amt_v9 = 0
                sale_amt_v9_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                    'answer_content'].to_list()
                if '其他' in sale_amt_v9_lst or '间接出口' in sale_amt_v9_lst:
                    sale_channel_amt = df[(df['question_no'] == 'JXYX_SALE_YearBusinessVolume') &
                                          (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_channel_prop = df[(df['question_no'] == 'JXYX_SALE_BusinessVolumeProp') &
                                           (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_amt_v9 = 0
                    if len(sale_channel_amt) > 0:
                        for i in range(len(sale_channel_amt)):
                            sale_amt_v9 += float(sale_channel_amt[i]) / float(sale_channel_prop[i]) if float(
                                sale_channel_prop[i]) > 0 else 0
                        sale_amt_v9 = sale_amt_v9 / len(sale_channel_amt)
                else:
                    sale_amt_v9 = get_answer(df, 'JXYX_EXPORT_REBATE') / get_answer(df, 'JXYX_CUSTOME_RATIO') if get_answer(df, 'JXYX_CUSTOME_RATIO') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6, sale_amt_v7, sale_amt_v8, sale_amt_v9]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x

                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6 + sale_amt_v7 + sale_amt_v8 + sale_amt_v9
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8, sale_amt_v9)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8, sale_amt_v9)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 8 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            if industry == 'X_SERVICE' or industry == 'X_SERVICE_V2':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JYXX_NOS_LastYearSale')
                sale_amt_v3 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop3 = len(str(m_list[0]).split(','))
                        sale_amt_v3 += amt3 * prop3
                sale_amt_v4 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v5 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v6 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 5 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost') + get_answer(df, 'XSEJCBXX_WagesCost')
            if industry == 'X_MANUFACTURE' or industry == 'X_MANUFACTURE_V2':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_BT_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(
                            sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_LPC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(
                            sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v6 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v7 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                # sale_amt_v8 = 0
                sale_amt_v8_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                    'answer_content'].to_list()
                if '其他' in sale_amt_v8_lst or '间接出口' in sale_amt_v8_lst:
                    sale_channel_amt = df[(df['question_no'] == 'JXYX_SALE_YearBusinessVolume') &
                                          (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_channel_prop = df[(df['question_no'] == 'JXYX_SALE_BusinessVolumeProp') &
                                           (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_amt_v8 = 0
                    if len(sale_channel_amt) > 0:
                        for i in range(len(sale_channel_amt)):
                            sale_amt_v8 += float(sale_channel_amt[i]) / float(sale_channel_prop[i]) if float(
                                sale_channel_prop[i]) > 0 else 0
                        sale_amt_v8 = sale_amt_v8 / len(sale_channel_amt)
                else:
                    sale_amt_v8 = get_answer(df, 'JXYX_EXPORT_REBATE') / get_answer(df, 'JXYX_CUSTOME_RATIO') if get_answer(df, 'JXYX_CUSTOME_RATIO') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6, sale_amt_v7, sale_amt_v8]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6 + sale_amt_v7 + sale_amt_v8
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 7 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            if industry == 'X_INDUSTRY' or industry == 'X_INDUSTRY_V2':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JYXX_BAP_LastYearFinishQuantity')
                sale_amt_v3 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') - get_answer(df,
                                                                                             'XSEJCBXX_RunningWaterAmount')
                sale_amt_v4 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_amt_v5 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 4 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost') + get_answer(df, 'XSEJCBXX_WagesCost')
            if industry == 'X_UNIVERSAL' or industry == 'X_UNIVERSAL_V2':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v3 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            self.variables['weight_year_sale_amt'] = sale_amt
            self.variables['this_year_sale_amt'] = get_answer(df, 'XSEJCBXX_TYearSalesVolume')
            self.variables['last_year_sale_amt'] = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
            self.variables['before_last_year_sale_amt'] = get_answer(df, 'XSEJCBXX_TTwoYearSalesVolume')

            # 损益表-毛利润
            gross_profit = sale_amt - flexible_cost

            # 损益表-毛利润率
            # gross_profit_ratio = gross_profit / sale_amt

            # 损益表-营业固定成本
            fixed_cost = get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') - \
                         flexible_cost - \
                         get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')

            # 损益表-其他支出
            other_cost = get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')

            # 损益表-其他收入
            other_income = get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount') + \
                           get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount') + \
                           get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome')

            # 损益表-净利润
            net_profit_value = gross_profit - fixed_cost - other_cost + other_income

            # T-1年净利润金额
            net_profit_t1 = get_answer(df, 'JYLR_LastYearValue')

            # 损益表-营业额 * 净利润率
            cal_net_profit_value = sale_amt * get_answer(df, 'JYLR_NetProfit')

            # 店面净利润合计
            stores_net_profit_value = get_answer(df, 'JYXX_NOS_NetProfit')

            # 加权净利润
            net_profit_v1 = (net_profit_value + net_profit_t1 + cal_net_profit_value) / 3
            net_profit_v2 = (net_profit_value + net_profit_t1 + cal_net_profit_value + stores_net_profit_value) / 4
            self.variables['net_profit'] = net_profit_v1 if industry not in ['X_SERVICE','X_SERVICE_V2'] else net_profit_v2
            self.variables['t0_year_net_profit'] = get_answer(df, 'JYLR_NPC_NetProfit')
            self.variables['last_year_net_profit'] = net_profit_t1
            self.variables['before_last_net_profit'] = get_answer(df, 'JYLR_BeforeYearValue')

            # 货币资金 = 个人资产 流动资产-货币资金：近6个月日均 + 企业资产 经营性流动资产-货币资金：近6个月日均*B模块 实际持股份额
            asset_cash = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, 'QYZCFL_JYXLDZCHBZJ_HalfYearDayAvg') * fundratio

            # 应收账款 = G模块 sum(企业资产 经营性流动资产-应收账款：现值 *B模块 实际持股份额)
            asset_receivable = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') * fundratio

            # 存货 = G模块 sum(企业资产 经营性流动资产-存货：现值*B模块 实际持股份额)
            asset_stock = get_answer(df, 'QYZCFL_JYXLDZCCH_PresentValue') * fundratio

            # 预付账款 = G模块 sum(经营性流动资产-预付账款（含项目保证金）：现值)*B模块 实际持股份额)
            asset_prepayment = get_answer(df, 'QYZCFL_JYXLDZCYFZK_PresentValue') * fundratio

            # 固定资产
            # 不动产总价值 = 个人不动产现值 + 企业不动产现值
            # 不动产净值 = 个人不动产净值 + 企业不动产净值
            # 不动产占比 = 不动产总价值 / 总资产
            query_data = self.full_msg['strategyParam']['queryData']
            app_no = self.full_msg['strategyParam']['operaNo']
            basic_share_df = check_fundratio1(app_no)
            target_list = []
            for data in query_data:
                types = data.get("surveyType")
                name = data.get("name") if types is None or types == 'T0' else ''
                # name = data.get("name")
                target_list.append(name)
            asset_fixed = 0
            house_value = 0
            real_estate_amt = 0
            real_estate_net_amt = 0
            for data in query_data:
                name = data.get("name")
                user_type = data.get("userType")
                relation = data.get("relation")
                types = data.get("surveyType")
                # fund_ratio = data.get("fundratio") if user_type == 'COMPANY' and relation != 'GUARANTOR' and data.get("fundratio") is not None else 0
                value1 = 0
                value1_net = 0
                value2 = 0
                value2_net = 0
                value3 = 0
                value3_net = 0
                value4 = 0
                value5 = 0
                value6 = 0
                value7 = 0
                value7_net = 0
                value8 = 0
                fund_ratio = 0
                if relation != 'GUARANTOR' or types == 'T0':
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCTD_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df1 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCTD_Owner', 'QYZCFL_GDZCTD_PresentPrice', 'QYZCFL_GDZCTD_NetValue',
                             'QYZCFL_GDZCTD_Ratio'])]
                        data1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
                        if data1.shape[0] > 0:
                            com_td_value = data1[(data1['QYZCFL_GDZCTD_PresentPrice'] != '') &
                                                 (data1['QYZCFL_GDZCTD_Owner'] == name)][
                                'QYZCFL_GDZCTD_PresentPrice'].to_list()
                            com_td_net_value = data1[(data1['QYZCFL_GDZCTD_NetValue'] != '') &
                                                     (data1['QYZCFL_GDZCTD_Owner'] == name)][
                                'QYZCFL_GDZCTD_NetValue'].to_list()
                            com_td_prop = data1[(data1['QYZCFL_GDZCTD_Ratio'] != '') &
                                                (data1['QYZCFL_GDZCTD_Owner'] == name)]['QYZCFL_GDZCTD_Ratio'].to_list()
                            for i in range(len(com_td_value)):
                                value1 += float(com_td_value[i]) * float(com_td_prop[i]) * fund_ratio
                            for j in range(len(com_td_net_value)):
                                value1_net += float(com_td_net_value[j]) * float(com_td_prop[j]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCCF_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df2 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCCF_Owner', 'QYZCFL_GDZCCF_PresentPrice', 'QYZCFL_GDZCCF_NetValue',
                             'QYZCFL_GDZCCF_Ratio'])]
                        data2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
                        if data2.shape[0] > 0:
                            com_cf_value = data2[(data2['QYZCFL_GDZCCF_PresentPrice'] != '') &
                                                 (data2['QYZCFL_GDZCCF_Owner'] == name)][
                                'QYZCFL_GDZCCF_PresentPrice'].to_list()
                            com_cf_net_value = data2[(data2['QYZCFL_GDZCCF_NetValue'] != '') &
                                                     (data2['QYZCFL_GDZCCF_Owner'] == name)][
                                'QYZCFL_GDZCCF_NetValue'].to_list()
                            com_cf_prop = data2[(data2['QYZCFL_GDZCCF_Ratio'] != '') &
                                                (data2['QYZCFL_GDZCCF_Owner'] == name)]['QYZCFL_GDZCCF_Ratio'].to_list()
                            for i in range(len(com_cf_value)):
                                value2 += float(com_cf_value[i]) * float(com_cf_prop[i]) * fund_ratio
                            for j in range(len(com_cf_net_value)):
                                value2_net += float(com_cf_net_value[j]) * float(com_cf_prop[j]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df3 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCFC_Owner', 'QYZCFL_GDZCFC_PresentPrice', 'QYZCFL_GDZCFC_NetValue',
                             'QYZCFL_GDZCFC_Ratio'])]
                        data3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
                        if data3.shape[0] > 0:
                            com_fc_value = data3[(data3['QYZCFL_GDZCFC_PresentPrice'] != '') &
                                                 (data3['QYZCFL_GDZCFC_Owner'] == name)][
                                'QYZCFL_GDZCFC_PresentPrice'].to_list()
                            com_fc_net_value = data3[(data3['QYZCFL_GDZCFC_NetValue'] != '') &
                                                     (data3['QYZCFL_GDZCFC_Owner'] == name)][
                                'QYZCFL_GDZCFC_NetValue'].to_list()
                            com_fc_prop = data3[(data3['QYZCFL_GDZCFC_Ratio'] != '') &
                                                (data3['QYZCFL_GDZCFC_Owner'] == name)]['QYZCFL_GDZCFC_Ratio'].to_list()
                            for i in range(len(com_fc_value)):
                                value3 += float(com_fc_value[i]) * float(com_fc_prop[i]) * fund_ratio
                            for j in range(len(com_fc_net_value)):
                                value3_net += float(com_fc_net_value[j]) * float(com_fc_prop[j]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCSB_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df4 = df[df['question_no'].isin(['QYZCFL_GDZCSB_Owner', 'QYZCFL_GDZCSB_PresentValue'])]
                        data4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
                        if data4.shape[0] > 0:
                            list4 = data4[(data4['QYZCFL_GDZCSB_PresentValue'] != '') &
                                          (data4['QYZCFL_GDZCSB_Owner'] == name)][
                                'QYZCFL_GDZCSB_PresentValue'].to_list()
                            for i in range(len(list4)):
                                value4 += float(list4[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df5 = df[df['question_no'].isin(['QYZCFL_GDZCQC_Owner', 'QYZCFL_GDZCQC_PresentValue'])]
                        data5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
                        if data5.shape[0] > 0:
                            list5 = data5[(data5['QYZCFL_GDZCQC_PresentValue'] != '') &
                                          (data5['QYZCFL_GDZCQC_Owner'] == name)][
                                'QYZCFL_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list5)):
                                value5 += float(list5[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCQT_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df6 = df[df['question_no'].isin(['QYZCFL_GDZCQT_Owner', 'QYZCFL_GDZCQT_PresentValue'])]
                        data6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
                        if data6.shape[0] > 0:
                            list6 = data6[(data6['QYZCFL_GDZCQT_PresentValue'] != '') &
                                          (data6['QYZCFL_GDZCQT_Owner'] == name)][
                                'QYZCFL_GDZCQT_PresentValue'].to_list()
                            for i in range(len(list6)):
                                value6 += float(list6[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'GRZCFL_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df7 = df[df['question_no'].isin(
                            ['GRZCFL_GDZCFC_Owner', 'GRZCFL_GDZCFC_PresentPrice', 'GRZCFL_GDZCFC_NetValue',
                             'GRZCFL_GDZCFC_Ratio'])]
                        data7 = unstack_df(df7, 'question_no', 'answer_content', 'row_num')
                        if data7.shape[0] > 0:
                            per_fc_value = data7[(data7['GRZCFL_GDZCFC_PresentPrice'] != '') &
                                                 (data7['GRZCFL_GDZCFC_Owner'] == name)][
                                'GRZCFL_GDZCFC_PresentPrice'].to_list()
                            per_fc_net_value = data7[(data7['GRZCFL_GDZCFC_NetValue'] != '') &
                                                     (data7['GRZCFL_GDZCFC_Owner'] == name)][
                                'GRZCFL_GDZCFC_NetValue'].to_list()
                            per_fc_prop = data7[(data7['GRZCFL_GDZCFC_Ratio'] != '') &
                                                (data7['GRZCFL_GDZCFC_Owner'] == name)]['GRZCFL_GDZCFC_Ratio'].to_list()
                            for i in range(len(per_fc_value)):
                                value7 += float(per_fc_value[i]) * float(per_fc_prop[i])
                            for j in range(len(per_fc_net_value)):
                                value7_net += float(per_fc_net_value[j]) * float(per_fc_prop[j])
                    if name in df[(df['question_no'] == 'GRZCFL_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df8 = df[df['question_no'].isin(['GRZCFL_GDZCQC_Owner', 'GRZCFL_GDZCQC_PresentValue'])]
                        data8 = unstack_df(df8, 'question_no', 'answer_content', 'row_num')
                        if data8.shape[0] > 0:
                            list8 = data8[(data8['GRZCFL_GDZCQC_PresentValue'] != '') &
                                          (data8['GRZCFL_GDZCQC_Owner'] == name)][
                                'GRZCFL_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list8)):
                                value8 += float(list8[i])
                    asset_fixed_value = value1 + value2 + value3 + value4 + value5 + value6 + value7 + value8
                    house_value += value7
                    asset_fixed += asset_fixed_value
                    real_estate_amt += value1 + value2 + value3 + value7
                    real_estate_net_amt += value1_net + value2_net + value3_net + value7_net

            # 对外投资 = G模块 sum(企业资产  流动资产-对外投资:现值*B模块 实际持股份额+个人资产 流动资产-对外投资:现值)
            asset_investment = get_answer(df, 'GRZCFL_LDZCDWTZ_PresentValue') + \
                               get_answer(df, 'QYZCFL_LDZCDWTZ_PresentValue') * fundratio

            # 其他流动资产 = G模块 sum(企业资产 流动资产-其他：现值 * B3实际持股份额 + 个人资产 流动资产-股票/基金：现值 + 流动资产-其他：现值)
            asset_other_cash = get_answer(df, 'GRZCFL_LDZCGPJJ_PresentValue') + \
                               get_answer(df, 'GRZCFL_LDZCQT_PresentValue') + \
                               get_answer(df, 'QYZCFL_LDZCQT_PresentValue') * fundratio

            # 总资产 = 所有资产子项相加
            asset_amt = asset_cash + asset_receivable + asset_stock + asset_prepayment + asset_fixed + asset_investment + asset_other_cash

            # 征信负债
            # 个人征信负债
            # 银行负债-经营性贷款
            df1 = df[df['question_no'].isin(['GRFZFL_YHFZJYXDK_LoanAmount',
                                             'GRFZFL_YHFZJYXDK_LoanBalance',
                                             'GRFZFL_YHFZJYXDK_StartDate',
                                             'GRFZFL_YHFZJYXDK_DueDate',
                                             'GRFZFL_YHFZJYXDK_JointLoanMark'])]
            temp_df1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
            per_yh_jyxdk = 0
            if temp_df1.shape[0] > 0 and 'GRFZFL_YHFZJYXDK_JointLoanMark' in temp_df1.columns:
                temp_df1[['GRFZFL_YHFZJYXDK_LoanAmount', 'GRFZFL_YHFZJYXDK_LoanBalance']] = temp_df1[[
                    'GRFZFL_YHFZJYXDK_LoanAmount', 'GRFZFL_YHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df1[['GRFZFL_YHFZJYXDK_StartDate', 'GRFZFL_YHFZJYXDK_DueDate', 'GRFZFL_YHFZJYXDK_JointLoanMark']] = temp_df1[[
                    'GRFZFL_YHFZJYXDK_StartDate', 'GRFZFL_YHFZJYXDK_DueDate', 'GRFZFL_YHFZJYXDK_JointLoanMark']].fillna('')
                temp_df1['label'] = temp_df1.apply(
                    lambda x: x['GRFZFL_YHFZJYXDK_LoanAmount'] + x['GRFZFL_YHFZJYXDK_LoanBalance'] + x[
                        'GRFZFL_YHFZJYXDK_StartDate'] + x['GRFZFL_YHFZJYXDK_DueDate'], axis=1)
                temp_df1_1 = temp_df1[temp_df1['GRFZFL_YHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_YHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_yh_jyxdk = temp_df1_1['GRFZFL_YHFZJYXDK_LoanBalance'].astype(float).sum() + temp_df1[
                    ~temp_df1['GRFZFL_YHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_YHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df1.shape[0] > 0 and 'GRFZFL_YHFZJYXDK_JointLoanMark' not in temp_df1.columns:
                per_yh_jyxdk = get_answer(df, 'GRFZFL_YHFZJYXDK_LoanBalance')
            # 非银行机构负债-经营性贷款
            df2 = df[df['question_no'].isin(['GRFZFL_FYHFZJYXDK_LoanAmount',
                                             'GRFZFL_FYHFZJYXDK_LoanBalance',
                                             'GRFZFL_FYHFZJYXDK_StartDate',
                                             'GRFZFL_FYHFZJYXDK_DueDate',
                                             'GRFZFL_FYHFZJYXDK_JointLoanMark'])]
            temp_df2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
            per_fyh_jyxdk = 0
            if temp_df2.shape[0] > 0 and 'GRFZFL_FYHFZJYXDK_JointLoanMark' in temp_df2.columns:
                temp_df2[['GRFZFL_FYHFZJYXDK_LoanAmount', 'GRFZFL_FYHFZJYXDK_LoanBalance']] = temp_df2[[
                    'GRFZFL_FYHFZJYXDK_LoanAmount', 'GRFZFL_FYHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df2[['GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']] = temp_df2[[
                    'GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']].fillna('')
                temp_df2['label'] = temp_df2.apply(
                    lambda x: x['GRFZFL_FYHFZJYXDK_LoanAmount'] + x['GRFZFL_FYHFZJYXDK_LoanBalance'] + x[
                        'GRFZFL_FYHFZJYXDK_StartDate'] + x['GRFZFL_FYHFZJYXDK_DueDate'], axis=1)
                temp_df2_1 = temp_df2[temp_df2['GRFZFL_FYHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_FYHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_fyh_jyxdk = temp_df2_1['GRFZFL_FYHFZJYXDK_LoanBalance'].astype(float).sum() + temp_df2[
                    ~temp_df2['GRFZFL_FYHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_FYHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df2.shape[0] > 0 and 'GRFZFL_FYHFZJYXDK_JointLoanMark' not in temp_df2.columns:
                per_fyh_jyxdk = get_answer(df, 'GRFZFL_FYHFZJYXDK_LoanBalance')
            # 银行负债-消费性贷款（除房贷、车贷）
            df3 = df[df['question_no'].isin(['GRFZFL_YHFZXFXDK_LoanAmount',
                                             'GRFZFL_YHFZXFXDK_LoanBalance',
                                             'GRFZFL_YHFZXFXDK_StartDate',
                                             'GRFZFL_YHFZXFXDK_DueDate',
                                             'GRFZFL_YHFZXFXDK_JointLoanMark'])]
            temp_df3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
            per_yh_xfxdk = 0
            if temp_df3.shape[0] > 0 and 'GRFZFL_YHFZXFXDK_JointLoanMark' in temp_df3.columns:
                temp_df3[['GRFZFL_YHFZXFXDK_LoanAmount', 'GRFZFL_YHFZXFXDK_LoanBalance']] = temp_df3[[
                    'GRFZFL_YHFZXFXDK_LoanAmount', 'GRFZFL_YHFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df3[['GRFZFL_YHFZXFXDK_StartDate', 'GRFZFL_YHFZXFXDK_DueDate', 'GRFZFL_YHFZXFXDK_JointLoanMark']] = temp_df3[[
                    'GRFZFL_YHFZXFXDK_StartDate', 'GRFZFL_YHFZXFXDK_DueDate', 'GRFZFL_YHFZXFXDK_JointLoanMark']].fillna('')
                temp_df3['label'] = temp_df3.apply(
                    lambda x: x['GRFZFL_YHFZXFXDK_LoanAmount'] + x['GRFZFL_YHFZXFXDK_LoanBalance'] + x[
                        'GRFZFL_YHFZXFXDK_StartDate'] + x['GRFZFL_YHFZXFXDK_DueDate'], axis=1)
                temp_df3_1 = temp_df3[temp_df3['GRFZFL_YHFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_YHFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_yh_xfxdk = temp_df3_1['GRFZFL_YHFZXFXDK_LoanBalance'].astype(float).sum() + temp_df3[
                    ~temp_df3['GRFZFL_YHFZXFXDK_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_YHFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df3.shape[0] > 0 and 'GRFZFL_YHFZXFXDK_JointLoanMark' not in temp_df3.columns:
                per_yh_xfxdk = get_answer(df, 'GRFZFL_YHFZXFXDK_LoanBalance')
            # 非银行机构负债-消费性贷款（除房贷、车贷）
            df4 = df[df['question_no'].isin(['GRFZFL_FYHJGFZXFXDK_LoanAmount',
                                             'GRFZFL_FYHJGFZXFXDK_LoanBalance',
                                             'GRFZFL_FYHJGFZXFXDK_StartDate',
                                             'GRFZFL_FYHJGFZXFXDK_DueDate',
                                             'GRFZFL_FYHJGFZXFXDK_JointLoanMark'])]
            temp_df4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
            per_fyh_xfxdk = 0
            if temp_df4.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDK_JointLoanMark' in temp_df4.columns:
                temp_df4[['GRFZFL_FYHJGFZXFXDK_LoanAmount', 'GRFZFL_FYHJGFZXFXDK_LoanBalance']] = temp_df4[[
                    'GRFZFL_FYHJGFZXFXDK_LoanAmount', 'GRFZFL_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df4[['GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate', 'GRFZFL_FYHJGFZXFXDK_JointLoanMark']] = temp_df4[[
                    'GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate', 'GRFZFL_FYHJGFZXFXDK_JointLoanMark']].fillna('')
                temp_df4['label'] = temp_df4.apply(
                    lambda x: x['GRFZFL_FYHJGFZXFXDK_LoanAmount'] + x['GRFZFL_FYHJGFZXFXDK_LoanBalance'] + x[
                        'GRFZFL_FYHJGFZXFXDK_StartDate'] + x['GRFZFL_FYHJGFZXFXDK_DueDate'], axis=1)
                temp_df4_1 = temp_df4[temp_df4['GRFZFL_FYHJGFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_FYHJGFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_fyh_xfxdk = temp_df4_1['GRFZFL_FYHJGFZXFXDK_LoanBalance'].astype(float).sum() + temp_df4[
                    ~temp_df4['GRFZFL_FYHJGFZXFXDK_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_FYHJGFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df4.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDK_JointLoanMark' not in temp_df4.columns:
                per_fyh_xfxdk = get_answer(df, 'GRFZFL_FYHJGFZXFXDK_LoanBalance')
            # 银行负债-消费性贷款（仅房贷、车贷）
            df5 = df[df['question_no'].isin(['GRFZFL_YHFZXFXDKFC_LoanAmount',
                                             'GRFZFL_YHFZXFXDKFC_LoanBalance',
                                             'GRFZFL_YHFZXFXDKFC_StartDate',
                                             'GRFZFL_YHFZXFXDKFC_DueDate',
                                             'GRFZFL_YHFZXFXDKFC_JointLoanMark'])]
            temp_df5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
            per_yh_xfxdkfc = 0
            if temp_df5.shape[0] > 0 and 'GRFZFL_YHFZXFXDKFC_JointLoanMark' in temp_df5.columns:
                temp_df5[['GRFZFL_YHFZXFXDKFC_LoanAmount', 'GRFZFL_YHFZXFXDKFC_LoanBalance']] = temp_df5[[
                    'GRFZFL_YHFZXFXDKFC_LoanAmount', 'GRFZFL_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df5[['GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate', 'GRFZFL_YHFZXFXDKFC_JointLoanMark']] = temp_df5[[
                    'GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate', 'GRFZFL_YHFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df5['label'] = temp_df5.apply(
                    lambda x: x['GRFZFL_YHFZXFXDKFC_LoanAmount'] + x['GRFZFL_YHFZXFXDKFC_LoanBalance'] + x[
                        'GRFZFL_YHFZXFXDKFC_StartDate'] + x['GRFZFL_YHFZXFXDKFC_DueDate'], axis=1)
                temp_df5_1 = temp_df5[temp_df5['GRFZFL_YHFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_YHFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_yh_xfxdkfc = temp_df5_1['GRFZFL_YHFZXFXDKFC_LoanBalance'].astype(float).sum() + temp_df5[
                    ~temp_df5['GRFZFL_YHFZXFXDKFC_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_YHFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df5.shape[0] > 0 and 'GRFZFL_YHFZXFXDKFC_JointLoanMark' not in temp_df5.columns:
                per_yh_xfxdkfc = get_answer(df, 'GRFZFL_YHFZXFXDKFC_LoanBalance')
            # 非银行机构负债-消费性贷款（仅房贷、车贷）
            df6 = df[df['question_no'].isin(['GRFZFL_FYHJGFZXFXDKFC_LoanAmount',
                                             'GRFZFL_FYHJGFZXFXDKFC_LoanBalance',
                                             'GRFZFL_FYHJGFZXFXDKFC_StartDate',
                                             'GRFZFL_FYHJGFZXFXDKFC_DueDate',
                                             'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'])]
            temp_df6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
            per_fyh_xfxdkfc = 0
            if temp_df6.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark' in temp_df6.columns:
                temp_df6[['GRFZFL_FYHJGFZXFXDKFC_LoanAmount', 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance']] = temp_df6[[
                    'GRFZFL_FYHJGFZXFXDKFC_LoanAmount', 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df6[['GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate', 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']] = temp_df6[[
                    'GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate', 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df6['label'] = temp_df6.apply(
                    lambda x: x['GRFZFL_FYHJGFZXFXDKFC_LoanAmount'] + x['GRFZFL_FYHJGFZXFXDKFC_LoanBalance'] + x[
                        'GRFZFL_FYHJGFZXFXDKFC_StartDate'] + x['GRFZFL_FYHJGFZXFXDKFC_DueDate'], axis=1)
                temp_df6_1 = temp_df6[temp_df6['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
                per_fyh_xfxdkfc = temp_df6_1['GRFZFL_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum() + temp_df6[
                    ~temp_df6['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'].isin(['1', '2'])][
                    'GRFZFL_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df6.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark' not in temp_df6.columns:
                per_fyh_xfxdkfc = get_answer(df, 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance')
            per_credit_debt = per_yh_jyxdk + \
                              per_fyh_jyxdk + \
                              per_yh_xfxdk + \
                              per_fyh_xfxdk + \
                              per_yh_xfxdkfc + \
                              per_fyh_xfxdkfc + \
                              max(get_answer(df, 'GRFZFL_YHFZXYK_UsedQuota') +
                                  get_answer(df, 'GRFZFL_YHFZXYK_OverdrawBalance'),
                                  get_answer(df, 'GRFZFL_YHFZXYK_HalfYearAvgUsedQuota') +
                                  get_answer(df, 'GRFZFL_YHFZXYK_HalfYearAvgOverBalance'))

            # 企业征信负债
            com_debt_bh = 0
            com_debt_bh_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHBH_LoanBalance']['answer_content'].to_list()
            com_debt_bh_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHBH_MarginRatio']['answer_content'].to_list()
            if len(com_debt_bh_bal_lst) > 0 and len(com_debt_bh_prop_lst) > 0:
                com_debt_bh_bal = ['0' if x is None or x == '' else x for x in com_debt_bh_bal_lst]
                com_debt_bh_prop = ['0' if x is None or x == '' else x for x in com_debt_bh_prop_lst]
                for i in range(len(com_debt_bh_bal)):
                    com_debt_bh += float(com_debt_bh_bal[i]) * (1 - float(com_debt_bh_prop[i]))
            com_debt_hp = 0
            com_debt_hp_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHCDHP_LoanBalance']['answer_content'].to_list()
            com_debt_hp_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHCDHP_MarginRatio']['answer_content'].to_list()
            if len(com_debt_hp_bal_lst) > 0 and len(com_debt_hp_prop_lst) > 0:
                com_debt_hp_bal = ['0' if x is None or x == '' else x for x in com_debt_hp_bal_lst]
                com_debt_hp_prop = ['0' if x is None or x == '' else x for x in com_debt_hp_prop_lst]
                for i in range(len(com_debt_hp_bal)):
                    com_debt_hp += float(com_debt_hp_bal[i]) * (1 - float(com_debt_hp_prop[i]))
            com_debt_xyz = 0
            com_debt_xyz_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZXYZ_LoanBalance']['answer_content'].to_list()
            com_debt_xyz_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZXYZ_MarginRatio']['answer_content'].to_list()
            if len(com_debt_xyz_bal_lst) > 0 and len(com_debt_xyz_prop_lst) > 0:
                com_debt_xyz_bal = ['0' if x is None or x == '' else x for x in com_debt_xyz_bal_lst]
                com_debt_xyz_prop = ['0' if x is None or x == '' else x for x in com_debt_xyz_prop_lst]
                for i in range(len(com_debt_xyz_bal)):
                    com_debt_xyz += float(com_debt_xyz_bal[i]) * (1 - float(com_debt_xyz_prop[i]))
            com_debt_qt = 0
            com_debt_qt_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZQT_LoanBalance']['answer_content'].to_list()
            com_debt_qt_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZQT_MarginRatio']['answer_content'].to_list()
            if len(com_debt_qt_bal_lst) > 0 and len(com_debt_qt_prop_lst) > 0:
                com_debt_qt_bal = ['0' if x is None or x == '' else x for x in com_debt_qt_bal_lst]
                com_debt_qt_prop = ['0' if x is None or x == '' else x for x in com_debt_qt_prop_lst]
                for i in range(len(com_debt_qt_bal)):
                    com_debt_qt += float(com_debt_qt_bal[i]) * (1 - float(com_debt_qt_prop[i]))
            com_credit_debt = get_answer(df, 'QYFZFL_ZXFZZCQJK_LoanBalance') + \
                              get_answer(df, 'QYFZFL_ZXFZDQJK_LoanBalance') + \
                              get_answer(df, 'QYFZFL_ZXFZXHTZ_LoanBalance') + \
                              com_debt_bh + com_debt_hp + com_debt_xyz + com_debt_qt
            credit_debt = per_credit_debt + com_credit_debt

            # 对外担保负债
            external_guar = get_answer(df, 'GRFZFL_QTFZDWDB_GuaranteeBalance') + \
                            get_answer(df, 'QYFZFL_QTFZDWDB_GuaranteeBalance') * fundratio

            # 应付账款负债
            payable_debt = get_answer(df, 'QYFZFL_JYXFZYFZK_PayAmount') * fundratio

            # 预收账款负债
            prereceive_debt = get_answer(df, 'QYFZFL_JYXFZYSZK_AdvanceBalance') * fundratio

            # 其他负债
            other_debt = get_answer(df, 'GRFZFL_QTFZ_DebtBalance') + \
                         get_answer(df, 'QYFZFL_QTFZ_DebtBalance') * fundratio

            # 总负债 = 所有资产子项相加
            # 总负债 = 所有资产子项相加(计算资产负债率，对外担保按照50%折算)
            debt_amt = credit_debt + external_guar + payable_debt + prereceive_debt + other_debt
            debt_amt1 = credit_debt + external_guar * 0.5 + payable_debt + prereceive_debt + other_debt
            # 资产负债率
            self.variables['asset_debt_ratio'] = round(debt_amt1 / asset_amt, 6) if asset_amt > 0 else 1
            # 不动产现值
            self.variables['real_estate_worth'] = real_estate_amt
            # 不动产净值
            self.variables['real_estate_net_worth'] = real_estate_net_amt

            # 不动产于总资产占比
            self.variables['real_estate_prop'] = round(real_estate_amt / asset_amt, 6) if asset_amt > 0 else 0
            # 净资产
            self.variables['net_asset_amt'] = asset_amt - debt_amt1
            # 近6个月结息日均
            self.variables['interest_daily_amt'] = get_answer(df, 'JKR_KJXLSXX_SettleInterestDayAvgDeposit')
            # 主营行业
            bus_list = df[df['question_no'] == 'DKGK_MainIndustry']['answer_content'].tolist()
            if len(bus_list) > 0:
                main_business = bus_list[0].split(',')[-1]
                self.variables['main_business'] = main_business
            # 主营行业的经营年限
            if len(if_com_apply) > 0:
                self.variables['business_years'] = get_answer(df, 'JYLS_BusinessYears')
            else:
                self.variables['business_years'] = year_df['open_year'].to_list()[0] if len(year_df) > 0 else 2
            # 年龄
            now = datetime.now()
            if self.base_type == "U_PERSONAL":
                age = now.year - int(self.id_card_no[6:10])
                if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
                    age -= 1
                self.variables['main_age'] = age
            if self.base_type == "U_COMPANY":
                temp_df1 = pd.DataFrame()
                for i in query_data:
                    idno = i.get('idno')
                    relation = i.get('relation')
                    res = [[idno, relation]]
                    temp_df2 = pd.DataFrame(res, columns=['idno', 'relation'])
                    temp_df1 = temp_df1.append(temp_df2)
                if temp_df1.shape[0] > 0:
                    if 'CONTROLLER' in temp_df1['relation'].to_list() and 'LEGAL' in temp_df1['relation'].to_list():
                        age_str = temp_df1[temp_df1['relation'] == 'LEGAL']['idno'].to_list()[0]
                        age = now.year - int(age_str[6:10])
                        if pd.to_datetime(age_str[6:14]) + offsets.DateOffset(months=age * 12) < now:
                            age -= 1
                        self.variables['main_age'] = age
                    elif 'CONTROLLER' in temp_df1['relation'].to_list() and 'LEGAL' not in temp_df1[
                        'relation'].to_list():
                        age_str = temp_df1[temp_df1['relation'] == 'CONTROLLER']['idno'].to_list()[0]
                        age = now.year - int(age_str[6:10])
                        if pd.to_datetime(age_str[6:14]) + offsets.DateOffset(months=age * 12) < now:
                            age -= 1
                        self.variables['main_age'] = age
                    elif 'CONTROLLER' not in temp_df1['relation'].to_list() and 'LEGAL' in temp_df1[
                        'relation'].to_list():
                        age_str = temp_df1[temp_df1['relation'] == 'LEGAL']['idno'].to_list()[0]
                        age = now.year - int(age_str[6:10])
                        if pd.to_datetime(age_str[6:14]) + offsets.DateOffset(months=age * 12) < now:
                            age -= 1
                        self.variables['main_age'] = age
                    else:
                        self.variables['main_age'] = 45
                else:
                    self.variables['main_age'] = 45
            # 目前的经营场地是租赁的还是自有
            temp_list = df[df['question_no'] == 'JYLS_BusinessSiteLeasedOrOwned']['answer_content'].tolist()
            if len(temp_list) > 0:
                # 经营地是自有还是租赁
                self.variables['owner_type'] = temp_list[0]
            # 对外投资金额
            self.variables['invest_amt'] = get_answer(df, 'QYZCFL_LDZCDWTZ_InvestAmount')
            # 未来一年继续投入的资金
            self.variables['invested_capital'] = get_answer(df, 'QYZCFL_LDZCDWTZ_FutureInvestAmount')
            # 对外投资分红
            self.variables['invest_bonus'] = get_answer(df, 'QYZCFL_LDZCDWTZ_YearShareAmount')
            # 近一年净利润金融
            self.variables['this_year_net_profit'] = net_profit_t1

    def _credit_var(self):
        survey_df = self._basic_df()
        df = self._credit_var_person1()
        df['total_credit_used_rate'] = df['total_credit_used_rate'].apply(
            lambda x: float(x.split('%')[0]) / 100 if (x is not None or x != '') and x != 0 else 0)
        temp_df1 = pd.DataFrame()
        query_data = self.full_msg['strategyParam']['queryData']
        lst_spouse_name = \
        survey_df[(survey_df['question_no'] == 'JKR_GLXZ_SpouseName') & (survey_df['answer_content'] != '')][
            'answer_content'].to_list()
        survey_spouse_name = lst_spouse_name[0].split('(')[0] if len(lst_spouse_name) > 0 else ''
        for i in query_data:
            user_name = i.get('name')
            relation = i.get('relation')
            cus_type = '' if i.get('guarantorRelEnum') is None else i.get('guarantorRelEnum')
            res = [[user_name, relation, cus_type]]
            temp_df2 = pd.DataFrame(res, columns=['user_name', 'relation', 'cus_type'])
            temp_df1 = temp_df1.append(temp_df2)
        if temp_df1.shape[0] > 0:
            if_com_apply = \
            survey_df[(survey_df['question_no'] == 'DKGK_MainEnterprise') & (survey_df['answer_content'] != '')][
                'answer_content'].to_list()
            if len(if_com_apply) > 0:
                main_name = temp_df1[temp_df1['relation'] == 'MAIN']
                if main_name.shape[0] > 0:
                    name = main_name['user_name'].to_list()[0]
                    main_df = df[df['name'] == name].drop_duplicates(subset=['idno'], keep='first')
                    if main_df.shape[0] > 0:
                        self.variables['unsettled_business_loan_org_avg'] = \
                        main_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                        self.variables['unsettled_business_loan_org_cnt'] = \
                        main_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                        self.variables['unsettled_consume_loan_org_cnt'] = \
                        main_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                        self.variables['loan_credit_query_3month_cnt'] = \
                        main_df['loan_credit_query_3month_cnt'].to_list()[0]
                        self.variables['total_credit_used_rate'] = main_df['total_credit_used_rate'].to_list()[0]
                        self.variables['credit_overdrawn_min_payed_cnt'] = main_df['credit_min_payed_number'].to_list()[
                            0]
                main_spouse_name = temp_df1[(temp_df1['cus_type'] == 'M1') |
                                            (temp_df1['relation'] == 'SPOUSE') |
                                            ((temp_df1['relation'] == 'CO_BORROWER') & (
                                                        temp_df1['user_name'] == survey_spouse_name)) |
                                            ((temp_df1['relation'] == 'GUARANTOR') & (
                                                        temp_df1['user_name'] == survey_spouse_name))]
                if main_spouse_name.shape[0] > 0:
                    spouse_name = main_spouse_name['user_name'].to_list()[0]
                    spouse_df = df[df['name'] == spouse_name].drop_duplicates(subset=['idno'], keep='first')
                    if spouse_df.shape[0] > 0:
                        self.variables['unsettled_business_loan_org_avg_spouse'] = \
                        spouse_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                        self.variables['unsettled_business_loan_org_cnt_spouse'] = \
                        spouse_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                        self.variables['unsettled_consume_loan_org_cnt_spouse'] = \
                        spouse_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                        self.variables['loan_credit_query_3month_cnt_spouse'] = \
                        spouse_df['loan_credit_query_3month_cnt'].to_list()[0]
                        self.variables['total_credit_used_rate_spouse'] = spouse_df['total_credit_used_rate'].to_list()[
                            0]
                        self.variables['credit_overdrawn_min_payed_cnt_spouse'] = \
                        spouse_df['credit_min_payed_number'].to_list()[0]
            else:
                if 'CONTROLLER' in temp_df1['relation'].to_list() and 'LEGAL' in temp_df1['relation'].to_list():
                    main_name = temp_df1[temp_df1['relation'] == 'CONTROLLER']['user_name'].to_list()
                    if len(main_name) > 0:
                        main_df = df[df['name'] == main_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if main_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg'] = \
                            main_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt'] = \
                            main_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt'] = \
                            main_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt'] = \
                            main_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate'] = main_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt'] = \
                            main_df['credit_min_payed_number'].to_list()[0]
                    main_spouse_name = temp_df1[temp_df1['relation'] == 'CONTROLLER_SPOUSE']['user_name'].to_list()
                    if len(main_spouse_name) > 0:
                        spouse_df = df[df['name'] == main_spouse_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if spouse_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg_spouse'] = \
                            spouse_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt_spouse'] = \
                            spouse_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate_spouse'] = \
                            spouse_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt_spouse'] = \
                            spouse_df['credit_min_payed_number'].to_list()[0]
                elif 'CONTROLLER' in temp_df1['relation'].to_list() and 'LEGAL' not in temp_df1['relation'].to_list():
                    main_name = temp_df1[temp_df1['relation'] == 'CONTROLLER']['user_name'].to_list()
                    if len(main_name) > 0:
                        main_df = df[df['name'] == main_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if main_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg'] = \
                            main_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt'] = \
                            main_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt'] = \
                            main_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt'] = \
                            main_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate'] = main_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt'] = \
                            main_df['credit_min_payed_number'].to_list()[0]
                    main_spouse_name = temp_df1[temp_df1['relation'] == 'CONTROLLER_SPOUSE']['user_name'].to_list()
                    if len(main_spouse_name) > 0:
                        spouse_df = df[df['name'] == main_spouse_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if spouse_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg_spouse'] = \
                            spouse_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt_spouse'] = \
                            spouse_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate_spouse'] = \
                            spouse_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt_spouse'] = \
                            spouse_df['credit_min_payed_number'].to_list()[0]
                elif 'CONTROLLER' not in temp_df1['relation'].to_list() and 'LEGAL' in temp_df1['relation'].to_list():
                    main_name = temp_df1[temp_df1['relation'] == 'LEGAL']['user_name'].to_list()
                    if len(main_name) > 0:
                        main_df = df[df['name'] == main_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if main_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg'] = \
                            main_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt'] = \
                            main_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt'] = \
                            main_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt'] = \
                            main_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate'] = main_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt'] = \
                            main_df['credit_min_payed_number'].to_list()[0]
                    main_spouse_name = temp_df1[temp_df1['relation'] == 'LEGAL_SPOUSE']['user_name'].to_list()
                    if len(main_spouse_name) > 0:
                        spouse_df = df[df['name'] == main_spouse_name[0]].drop_duplicates(subset=['idno'], keep='first')
                        if spouse_df.shape[0] > 0:
                            self.variables['unsettled_business_loan_org_avg_spouse'] = \
                            spouse_df['unsettled_busLoan_org_avg_re_guar'].to_list()[0]
                            self.variables['unsettled_business_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_busLoan_agency_number_re_guar'].to_list()[0]
                            self.variables['unsettled_consume_loan_org_cnt_spouse'] = \
                            spouse_df['unsettled_org_re_house_car_cnt'].to_list()[0]
                            self.variables['loan_credit_query_3month_cnt_spouse'] = \
                            spouse_df['loan_credit_query_3month_cnt'].to_list()[0]
                            self.variables['total_credit_used_rate_spouse'] = \
                            spouse_df['total_credit_used_rate'].to_list()[0]
                            self.variables['credit_overdrawn_min_payed_cnt_spouse'] = \
                            spouse_df['credit_min_payed_number'].to_list()[0]

    # 90未说明
    # 40离婚
    # 30丧偶
    # 23复婚
    # 22再婚
    # 21初婚
    # 20已婚
    # 10未婚
    def _trans_marriage_stauts(self):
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

    def _can_credit(self):
        template_no = self.variables['template_no']
        if template_no not in  ['X_UNIVERSAL','X_UNIVERSAL_V2']:
            last_year_net_profit = self.variables['last_year_net_profit']
            if last_year_net_profit == 0:
                self.variables['can_credit'] = 1
            last_year_sale_amt = self.variables['last_year_sale_amt']
            if last_year_sale_amt == 0:
                self.variables['can_credit'] = 1
        else:
            business_years = self.variables['business_years']
            if business_years <= 1:
                self.variables['can_credit'] = 1
            net_asset_amt = self.variables['net_asset_amt']
            if net_asset_amt <= 0:
                self.variables['can_credit'] = 1



    def transform(self):
        self.df = self._basic_df()
        self._trans_marriage_stauts()
        self._credit_var()
        # self._credit_var()
        # self._can_credit()
        self._model_info()
        self._interest_rate_model()
