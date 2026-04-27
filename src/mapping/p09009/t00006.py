import datetime
import json

import jsonpath
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio
from util.mysql_reader import sql_to_df

'''
保证人提额，调用多次
'''


class T00006(Transformer):

    def __init__(self):
        super().__init__()
        self.variables = {
            "guar_type": 0,
            "guar_this_year_net_profit": 0,
            "guar_last_year_net_profit": 0,  # a1 近一年净利润金额
            "guar_last_year_sale_amt": 0,
            "guar_real_estate_net_worth": 0,  # b1 不动产净值
            "guar_interest_daily_amt": 0,  # h 近6个月结息日均
            "guar_age": 0,  # 担保人年龄
            # "guar_unsettled_business_loan_org_avg": None,  # s11金融机构经营性贷款在贷机构户均（去除抵押贷和组合贷）
            # "guar_unsettled_business_loan_org_cnt": None,  # s12金融机构经营性贷款在贷机构家数（去除抵押贷和组合贷
            # "guar_unsettled_consume_loan_org_cnt": 0,
            # "guar_loan_credit_query_3month_cnt": None,  # s31近3个月贷款审批+贷记卡审批查询次数
            # "guar_total_credit_used_rate": None,  # s32贷记卡总透支率
            # "guar_credit_overdrawn_min_payed_cnt": None,  # s33贷记卡最低还款张数
            "guar_work_type": 0,  # 工作性质
            "guar_annual_income": 0,  # 可核实年收入是多少（万元）
            # "guar_house_loan": None,  # s11按揭房贷金额
            # "guar_unsettled_loan_org_cnt": None,  # s12金融机构贷款在贷机构家数（去除车贷、房贷）
            # "total_loan_overdue_count_last_2_years": None,  # 结清和在贷中，近2年所有贷款逾期次数（历史表现中，“逾期月数”项出现1的次数）
            "guar_last_year_revenue": 0,  # 去年营业额
            "is_primary_guarantor": 0,  # 是否为主担保人
            "guarantor_type": '',  # 担保人类型
            # "guar_house_loan_spouse": None,  # 配偶s11按揭房贷金额
            # "guar_unsettled_loan_org_cnt_spouse": None,  # 配偶s12金融机构贷款在贷机构家数（去除车贷、房贷）
            # "guar_loan_credit_query_3month_cnt_spouse": None,  # 配偶s31近3个月贷款审批+贷记卡审批查询次数
            # "guar_total_credit_used_rate_spouse": None,  # 配偶s32贷记卡总透支率
            # "guar_credit_overdrawn_min_payed_cnt_spouse": None,  # 配偶s33贷记卡最低还款张数
            # "unsettled_consume_loan_org_cnt": None,  # s13金融机构消费性贷款在贷机构家数（去除车贷、房贷）
            # "unsettled_consume_loan_org_cnt_spouse": None,  # 配偶s13金融机构消费性贷款在贷机构家数（去除车贷、房贷）
            "marriage_status":'', # 婚姻状态
        }

    # 取保证人问卷答案信息
    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s """
        guar_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        servey_type = self.origin_data['surveyType']
        if servey_type in ['T1', 'T2', 'T3', 'T4', 'T5']:
            guar_df = guar_df[guar_df['question_no'].str.startswith(servey_type)]
            return guar_df
        else:
            return pd.DataFrame()

    '''
    # 注意：主担保人参与提额，最多5个保证问卷，征信得分有3套
    保证人分经营性体外保证人（区分企业主体、个人主体）、非经营性体外保证人、道义保证人
    '''

    def _guar_variables(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 婚姻状态
            self.variables['marriage_status'] = self._marriage_status()
            # 担保人i 是否纳入额度模型
            guar_is_join_model = 0
            num = self.origin_data['surveyType']
            # 主担保人才参加提额
            temp_df = df[df['question_no'] == num + '_BZRBF_GuarantorPosition']
            guarantor_position = temp_df['answer_content'].tolist()[0]
            guar_is_join_model = 1 if guarantor_position == '主担保人' else 0
            guarantor_type = df[df['question_no'] == num + '_BZRBF_GuarantorType']['answer_content'].tolist()[0]
            self.variables['is_primary_guarantor'] = guar_is_join_model
            self.variables[
                'guarantor_type'] = '1' if guarantor_type == '经营性体外保证人' else '2' if guarantor_type == '非经营性体外保证人' else '3' if guarantor_type == '道义保证人' else '0'
            # 担保人i 纳入额度模型才加工指标
            if guar_is_join_model == 1 and guarantor_type == '经营性体外保证人':
                self._jyxtwbzr(df, num, guarantor_type)
            elif guar_is_join_model == 1 and guarantor_type == '非经营性体外保证人':
                self._fjyxtwbzr(df, num, guarantor_type)
            elif guar_is_join_model == 1 and guarantor_type == '道义保证人':
                self._dybzr(df, num, guarantor_type)

    # 婚姻状态
    def _marriage_status(self):
        if 'maritalStatus' not in self.origin_data:
            marriage_status="90"
        else:
            marriage_status=self.origin_data['maritalStatus']
        if marriage_status in ['20', '21', '22', '23']:
            marriage_status = "MARRIED"
        elif marriage_status == '10':
            marriage_status = "UNMARRIED"
        elif marriage_status == '40':
            marriage_status = "DIVORCE"
        elif marriage_status == '30':
            marriage_status = "WIDOWHOOD"
        else:
            marriage_status = "UNKNOWN"
        return marriage_status

    # 经营性体外保证人，分个人和企业2种
    def _jyxtwbzr(self, df, num, guarantor_type):
        guar_type = self.origin_data['userType']
        if guar_type == 'PERSONAL':
            self._jyxtwbzr_personal(df, num, guarantor_type)
        else:
            self._jyxtwbzr_ent(df, num, guarantor_type)

    def _jyxtwbzr_personal(self, df, num, guarantor_type):
        # 上年净利润金额
        guar_last_year_net_profit = get_answer(df, num + '_JYXTWBZR_JYXBZR_LastYearNetProfit')
        self.variables['guar_last_year_net_profit'] = guar_last_year_net_profit
        # 不动产净值
        self._real_estate_net_worth(df, num, guarantor_type)

        # 近6个月结息日均
        self.variables['guar_interest_daily_amt'] = get_answer(df,
                                                                      num + '_JYXTWBZR_KJXLSXX_InterestSettleDayAvg')
        # 担保人年龄
        self._guar_age()
        self._credit_var_jyx_person()

    def _jyxtwbzr_ent(self, df, num, guarantor_type):
        # 去年营业额
        last_year_sale_amt = get_answer(df, num + '_JYXTWBZR_JYXBZR_LastYearTurnover')
        self.variables['guar_last_year_revenue'] = last_year_sale_amt
        # 上年净利润金额
        guar_last_year_net_profit = get_answer(df, num + '_JYXTWBZR_JYXBZR_LastYearNetProfit')
        self.variables['guar_last_year_net_profit_' + num] = guar_last_year_net_profit
        self._real_estate_net_worth(df, num, guarantor_type)
        # 近6个月结息日均
        self.variables['guar_interest_daily_amt'] = get_answer(df,
                                                                      num + '_JYXTWBZR_KJXLSXX_InterestSettleDayAvg')
        # s11金融机构经营性贷款在贷机构户均（去除抵押贷和组合贷）
        # s12金融机构经营性贷款在贷机构家数（去除抵押贷和组合贷）
        # 企业征信系数，双数据源
        self._credit_var_jyx_ent()

    def _fjyxtwbzr(self, df, num, guarantor_type):
        # 不动产净值 个人房产，考虑持股比例
        self._real_estate_net_worth(df, num, guarantor_type)
        # 工作性质
        guar_work_type = \
            df[df['question_no'] == num + '_FJYXTWBZR_FJYXBZR_WorkUnitNature']['answer_content'].tolist()[
                0]
        self.variables['guar_work_type'] = guar_work_type
        # 可核实年收入是多少（万元）
        self.variables['guar_annual_income'] = get_answer(df,
                                                                 num + '_FJYXTWBZR_FJYXBZR_CheckPreYearIncome')
        # 担保人年龄
        self._guar_age()
        # 征信指标
        self._credit_var_fjyx()

    def _dybzr(self, df, num, guarantor_type):
        # 不动产净值 个人房产+企业房产+企业土地+企业厂房
        self._real_estate_net_worth(df, num, guarantor_type)
        # 担保人年龄
        self._guar_age()
        # 征信指标
        self._credit_var_fjyx()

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
            cus_no = self.origin_data['cusNo']
            funderatio_query = get_answer(
                df, num + '_JYXTWBZR_JYXBZR_ShareholdingRatio') if if_question_exist(
                df, num + '_JYXTWBZR_JYXBZR_ShareholdingRatio') == True else 1
            basic_share_df = check_fundratio(app_no,cus_no)
            target_list = []
            for data in self.cached_data:
                name = data['name']
                target_list.append(name)
            if not temp_1_df.empty:
                for index, row in temp_1_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_JYXTWBZR_COMPANY_GDZCFC_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio']) * float(row[
                                                                                                                 num + '_JYXTWBZR_COMPANY_GDZCFC_NetValue']) * funderatio
            if not temp_2_df.empty:
                for index, row in temp_2_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_JYXTWBZR_COMPANY_GDZCTD_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio']) * float(row[
                                                                                                                 num + '_JYXTWBZR_COMPANY_GDZCTD_NetValue']) * funderatio
            if not temp_3_df.empty:
                for index, row in temp_3_df.iterrows():
                    funderatio = basic_share_df[
                        (basic_share_df['basic_share_ent_name'] == row[num + '_JYXTWBZR_COMPANY_GDZCCF_Owner']) & (
                            basic_share_df['basic_share_holder_name'].isin(target_list))][
                        'basic_share_funded_ratio'].astype(float).sum() if basic_share_df.shape[
                                                                               0] > 0 and target_list != [] else 0
                    funderatio = funderatio if funderatio > 0 else funderatio_query
                    guar_real_estate_net_worth += float(row[num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio']) * float(row[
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
            cus_no = self.origin_data['cusNo']
            funderatio_query = get_answer(
                df, num + '_DYBZR_ShareholdingRatio') if if_question_exist(
                df, num + '_DYBZR_ShareholdingRatio') == True else 1
            basic_share_df = check_fundratio(app_no, cus_no)
            target_list = []
            for data in self.cached_data:
                name = data['name']
                target_list.append(name)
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
        self.variables['guar_real_estate_net_worth'] = guar_real_estate_net_worth

    def _credit_var_jyx_person(self):
        # 双数据源，需要访问defensor数据库，获取征信相关指标
        df = self._credit_var_person()  # 人征信指标
        if df.empty:
            return
        user_name = self.user_name
        mian_df = df[df['name'] == user_name].drop_duplicates(keep='last')
        if mian_df.shape[0] > 0:
            mian_df = mian_df.reset_index(drop=True)
            self.variables['guar_unsettled_business_loan_org_avg'] = mian_df.loc[0, 'unsettled_busLoan_org_avg_re_guar']
            self.variables['guar_unsettled_business_loan_org_cnt'] = mian_df.loc[
                0, 'unsettled_busLoan_agency_number_re_guar']
            self.variables['unsettled_consume_loan_org_cnt'] = mian_df.loc[0, 'unsettled_org_re_house_car_cnt']
            self.variables['guar_loan_credit_query_3month_cnt'] = mian_df.loc[0, 'loan_credit_query_3month_cnt']
            self.variables['guar_total_credit_used_rate'] = mian_df.loc[0, 'total_credit_used_rate']
            self.variables['guar_credit_overdrawn_min_payed_cnt'] = mian_df.loc[0, 'credit_min_payed_number']

        spouse_name = self.origin_data.get('spouse_name')
        if spouse_name is not None:
            spouse_df = df[df['name'] == spouse_name].drop_duplicates(keep='last')  # 查询到配偶的征信指标
            if spouse_df.shape[0] > 0:
                spouse_df = spouse_df.reset_index(drop=True)
                self.variables['guar_unsettled_business_loan_org_avg_spouse'] = spouse_df.loc[
                    0, 'unsettled_busLoan_org_avg_re_guar']
                self.variables['guar_unsettled_business_loan_org_cnt_spouse'] = spouse_df.loc[
                    0, 'unsettled_busLoan_agency_number_re_guar']
                self.variables['unsettled_consume_loan_org_cnt_spouse'] = spouse_df.loc[0, 'unsettled_org_re_house_car_cnt']
                self.variables['guar_loan_credit_query_3month_cnt_spouse'] = spouse_df.loc[
                    0, 'loan_credit_query_3month_cnt']
                self.variables['guar_total_credit_used_rate_spouse'] = spouse_df.loc[0, 'total_credit_used_rate']
                self.variables['guar_credit_overdrawn_min_payed_cnt_spouse'] = spouse_df.loc[0, 'credit_min_payed_number']

    def _credit_var_jyx_ent(self):
        # 企业征信指标
        sql = '''
            SELECT id,resp
                FROM biz_strategy_request
                WHERE report_req_no = (
                SELECT report_req_no FROM report_request WHERE product_code='07003' 
                AND out_apply_no = %(app_no)s AND request_status='DONE' 
                ORDER BY id DESC LIMIT 1
                )
                AND product_code = '07003'
                AND data_type = 'STRATEGY_RESULT'
                order by id desc limit 1
                        '''
        df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']}, db='defensor')  # 查询到企业的征信指标
        if df.shape[0]>0:
            df['idno']=jsonpath.jsonpath(json.loads(df['resp'][0]),"$.subject[0].queryData.idno")
            df['name']=jsonpath.jsonpath(json.loads(df['resp'][0]),"$.subject[0].queryData.name")
            df['unsettled_business_loan_org_avg'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.strategyInputVariables.unsettled_business_loan_org_avg")
            df['unsettled_business_loan_org_cnt'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.strategyInputVariables.unsettled_business_loan_org_cnt")
            df['total_loan_overdue_count_last_2_years'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.strategyInputVariables.total_loan_overdue_count_last_2_years")
            for data in self.full_msg.get('strategyParam').get('queryData'):
                if data['relation']=='MAIN' and data['userType']=='COMPANY':
                    if data['idno'] in list(df['idno']):
                        df=df[df['idno']==data['idno']]
                        break
                elif data['mainBusiness']==1:
                    if data['idno'] in list(df['idno']):
                        df=df[df['idno']==data['idno']]
                        break
                else:
                    pass
        if df.shape[0] > 0:
            self.variables['guar_unsettled_business_loan_org_avg'] = df.loc[0, 'unsettled_business_loan_org_avg']
            self.variables['guar_unsettled_business_loan_org_cnt'] = df.loc[0, 'unsettled_business_loan_org_cnt']
            self.variables['total_loan_overdue_count_last_2_years'] = df.loc[0, 'total_loan_overdue_count_last_2_years']

    def _credit_var_fjyx(self):
        df = self._credit_var_person()  # 人征信指标
        if df.empty:
            return
        user_name=self.user_name
        mian_df = df[df['name'] == user_name].drop_duplicates(keep='last')
        if mian_df.shape[0] > 0:
            mian_df = mian_df.reset_index(drop=True)
            self.variables['guar_unsettled_loan_org_cnt'] = mian_df.loc[0, 'unsettled_org_re_house_car_cnt']
            self.variables['guar_house_loan'] = mian_df.loc[0, 'house_loan']
            self.variables['guar_loan_credit_query_3month_cnt'] = mian_df.loc[0, 'loan_credit_query_3month_cnt']
            self.variables['guar_total_credit_used_rate'] = mian_df.loc[0, 'total_credit_used_rate']
            self.variables['guar_credit_overdrawn_min_payed_cnt'] = mian_df.loc[0, 'credit_min_payed_number']

        spouse_name = self.origin_data.get('spouse_name')
        if spouse_name is not None:
            spouse_df = df[df['name'] == spouse_name].drop_duplicates(keep='last')  # 查询到配偶的征信指标
            if spouse_df.shape[0] > 0:
                spouse_df = spouse_df.reset_index(drop=True)
                self.variables['guar_unsettled_loan_org_cnt_spouse'] = spouse_df.loc[0, 'unsettled_org_re_house_car_cnt']
                self.variables['guar_house_loan_spouse'] = spouse_df.loc[0, 'house_loan']
                self.variables['guar_loan_credit_query_3month_cnt_spouse'] = spouse_df.loc[
                    0, 'loan_credit_query_3month_cnt']
                self.variables['guar_total_credit_used_rate_spouse'] = spouse_df.loc[0, 'total_credit_used_rate']
                self.variables['guar_credit_overdrawn_min_payed_cnt_spouse'] = spouse_df.loc[0, 'credit_min_payed_number']

    def _credit_var_person(self):
        sql = '''
                            SELECT id,resp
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
        if df.shape[0]>0:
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
            df['total_credit_used_rate']=df['total_credit_used_rate'].apply(lambda x: float(x.split('%')[0]) / 100 if (x is not None or x != '') and x!=0 else 0)
            df['credit_min_payed_number'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                              "$.subject[0].queryData.strategyInputVariables.credit_min_payed_number")
        return df

    def _guar_age(self):
        # 担保人年龄
        now = datetime.datetime.now()
        age = now.year - int(self.id_card_no[6:10])
        if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
            age -= 1
        guar_age = age
        self.variables['guar_age'] = guar_age



    def transform(self):
        id_card_no = self.id_card_no
        self.df = self._basic_df()
        if self.df.empty or self.df.shape[0] == 0:
            return
        self._guar_variables()
