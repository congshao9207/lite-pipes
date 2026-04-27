import numpy as np

from mapping.tranformer import Transformer, get_answer, unstack_df, check_fundratio
from util.mysql_reader import sql_to_df

'''
问卷规则，保证人
'''


class T00008(Transformer):

    def __init__(self):
        super().__init__()
        self.variables = {
            "main_guar_debt_asset_ratio": 0,
            "guar_dy_net_asset": 0,
            "guarantor_type": "0",
            "is_primary_guarantor": 0,
            "guarantor_relationship": 0,  # 保证人与借款人的关系，父母/子女：0，除此之外为1
        }

    # 取保证人问卷答案信息
    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    '''
    # 注意：主担保人参与提额，最多5个保证问卷，征信得分有3套
    保证人分经营性体外保证人（区分企业主体、个人主体）、非经营性体外保证人、道义保证人
    '''

    def _guar_variables(self):
        df = self._basic_df()
        num = self.origin_data['surveyType']
        if df is not None and df.shape[0] > 0:
            if num != 'T0':
                # 主担保人才参加提额
                guar_is_join_model = 1 if \
                    df[df['question_no'] == num + '_BZRBF_GuarantorPosition']['answer_content'].to_list()[
                        0] == '主担保人' else 0
                guarantor_type = df[df['question_no'] == num + '_BZRBF_GuarantorType']['answer_content'].to_list()[0]
                self.variables['is_primary_guarantor'] = 1 if guar_is_join_model > 0 else 0
                self.variables[
                    'guarantor_type'] = '1' if guarantor_type == '经营性体外保证人' else '2' if guarantor_type == '非经营性体外保证人' else '3' if guarantor_type == '道义保证人' else '0'
                # 担保人i 纳入额度模型才加工指标
                if guar_is_join_model == 1 and guarantor_type in ['经营性体外保证人', '非经营性体外保证人']:
                    self._guar_main_rule(df, num)
                elif guarantor_type == '道义保证人':
                    self._guar_dy_rule(df, num)

    def _guar_main_rule(self, df, num):
        if df.shape[0] > 0:
            if_com_apply = \
                df[(df['question_no'] == num + '_JYXTWBZR_JYXBZR_MainEnterprise') & (df['answer_content'] != '')][
                    'answer_content'].to_list()
            fundratio = 1 if len(if_com_apply) > 0 else get_answer(df, num + '_JYXTWBZR_JYXBZR_ShareholdingRatio')
            # 货币资金 = 个人资产 流动资产-货币资金：近6个月日均 + 企业资产 经营性流动资产-货币资金：近6个月日均*B模块 实际持股份额
            asset_cash = get_answer(df, num + '_JYXTWBZR_PERSON_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, num + '_FJYXTWBZR_PERSON_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, num + '_JYXTWBZR_COMPANY_JYXLDZCHBZJ_HalfYearDayAvg') * fundratio

            # 应收账款 = G模块 sum(企业资产 经营性流动资产-应收账款：现值 *B模块 实际持股份额)
            asset_receivable = get_answer(df, num + '_JYXTWBZR_COMPANY_JYXLDZCYSZK_PresentValue') * fundratio

            # 存货 = G模块 sum(企业资产 经营性流动资产-存货：现值*B模块 实际持股份额)
            asset_stock = get_answer(df, num + '_JYXTWBZR_COMPANY_JYXLDZCCH_PresentValue') * fundratio

            # 预付账款 = G模块 sum(经营性流动资产-预付账款（含项目保证金）：现值)*B模块 实际持股份额)
            asset_prepayment = get_answer(df, num + '_JYXTWBZR_COMPANY_JYXLDZCYFZK_PresentValue') * fundratio

            # 固定资产 = G模块 sum(公司资产【固定资产-土地：所占比例*现值 + 固定资产-厂房：所占比例*现值 + 固定资产-房产：所占比例*现值 +
            # 固定资产-设备：现值 + 固定资产-车辆：现值 + 固定资产-其他：现值）】*("产权人"对应的实际持股份额)+
            # 个人资产【固定资产-房产(含自建房(有产证))：所占比例*现值 + 固定资产-汽车：现值 】)
            query_data = self.full_msg['strategyParam']['queryData']
            cus_no = '0' if self.origin_data['cusNo'] is None else self.origin_data['cusNo']
            app_no = self.full_msg['strategyParam']['operaNo']
            basic_share_df = check_fundratio(app_no, cus_no)
            target_list = []
            for data in query_data:
                types = data.get("surveyType")
                name = data.get("name") if types == num else ''
                # name = data.get("name")
                target_list.append(name)
            asset_fixed = 0
            for data in query_data:
                name = data.get("name")
                user_type = data.get("userType")
                relation = data.get('relation')
                g_enum = data.get("guarantorRelEnum")
                # fund_ratio = data.get("fundratio") if user_type == 'COMPANY' and relation == 'GUARANTOR' and data.get("fundratio") is not None else 0
                value1 = 0
                value2 = 0
                value3 = 0
                value4 = 0
                value5 = 0
                value6 = 0
                value7 = 0
                value8 = 0
                value9 = 0
                value10 = 0
                fund_ratio = 0
                if relation == 'GUARANTOR':
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCTD_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df1 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCTD_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCTD_PresentPrice',
                                                         num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio'])]
                        data1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
                        if data1.shape[0] > 0:
                            com_td_value = data1[(data1[num + '_JYXTWBZR_COMPANY_GDZCTD_PresentPrice'] != '') &
                                                 (data1[num + '_JYXTWBZR_COMPANY_GDZCTD_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCTD_PresentPrice'].to_list()
                            com_td_prop = data1[(data1[num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio'] != '') &
                                                (data1[num + '_JYXTWBZR_COMPANY_GDZCTD_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCTD_Ratio'].to_list()
                            for i in range(len(com_td_value)):
                                value1 += float(com_td_value[i]) * float(com_td_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCCF_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df2 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCCF_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCCF_PresentPrice',
                                                         num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio'])]
                        data2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
                        if data2.shape[0] > 0:
                            com_cf_value = data2[(data2[num + '_JYXTWBZR_COMPANY_GDZCCF_PresentPrice'] != '') &
                                                 (data2[num + '_JYXTWBZR_COMPANY_GDZCCF_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCCF_PresentPrice'].to_list()
                            com_cf_prop = data2[(data2[num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio'] != '') &
                                                (data2[num + '_JYXTWBZR_COMPANY_GDZCCF_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCCF_Ratio'].to_list()
                            for i in range(len(com_cf_value)):
                                value2 += float(com_cf_value[i]) * float(com_cf_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df3 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCFC_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCFC_PresentPrice',
                                                         num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio'])]
                        data3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
                        if data3.shape[0] > 0:
                            com_fc_value = data3[(data3[num + '_JYXTWBZR_COMPANY_GDZCFC_PresentPrice'] != '') &
                                                 (data3[num + '_JYXTWBZR_COMPANY_GDZCFC_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCFC_PresentPrice'].to_list()
                            com_fc_prop = data3[(data3[num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio'] != '') &
                                                (data3[num + '_JYXTWBZR_COMPANY_GDZCFC_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCFC_Ratio'].to_list()
                            for i in range(len(com_fc_value)):
                                value3 += float(com_fc_value[i]) * float(com_fc_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCSB_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df4 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCSB_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCSB_PresentValue'])]
                        data4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
                        if data4.shape[0] > 0:
                            list4 = data4[(data4[num + '_JYXTWBZR_COMPANY_GDZCSB_PresentValue'] != '') &
                                          (data4[num + '_JYXTWBZR_COMPANY_GDZCSB_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCSB_PresentValue'].to_list()
                            for i in range(len(list4)):
                                value4 += float(list4[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df5 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCQC_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCQC_PresentValue'])]
                        data5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
                        if data5.shape[0] > 0:
                            list5 = data5[(data5[num + '_JYXTWBZR_COMPANY_GDZCQC_PresentValue'] != '') &
                                          (data5[num + '_JYXTWBZR_COMPANY_GDZCQC_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list5)):
                                value5 += float(list5[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_COMPANY_GDZCQT_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df6 = df[df['question_no'].isin([num + '_JYXTWBZR_COMPANY_GDZCQT_Owner',
                                                         num + '_JYXTWBZR_COMPANY_GDZCQT_PresentValue'])]
                        data6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
                        if data6.shape[0] > 0:
                            list6 = data6[(data6[num + '_JYXTWBZR_COMPANY_GDZCQT_PresentValue'] != '') &
                                          (data6[num + '_JYXTWBZR_COMPANY_GDZCQT_Owner'] == name)][
                                num + '_JYXTWBZR_COMPANY_GDZCQT_PresentValue'].to_list()
                            for i in range(len(list6)):
                                value6 += float(list6[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_PERSON_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df7 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_GDZCFC_Owner',
                                                         num + '_JYXTWBZR_PERSON_GDZCFC_PresentPrice',
                                                         num + '_JYXTWBZR_PERSON_GDZCFC_Ratio'])]
                        data7 = unstack_df(df7, 'question_no', 'answer_content', 'row_num')
                        if data7.shape[0] > 0:
                            per_fc_value = data7[(data7[num + '_JYXTWBZR_PERSON_GDZCFC_PresentPrice'] != '') &
                                                 (data7[num + '_JYXTWBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_JYXTWBZR_PERSON_GDZCFC_PresentPrice'].to_list()
                            per_fc_prop = data7[(data7[num + '_JYXTWBZR_PERSON_GDZCFC_Ratio'] != '') &
                                                (data7[num + '_JYXTWBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_JYXTWBZR_PERSON_GDZCFC_Ratio'].to_list()
                            for i in range(len(per_fc_value)):
                                value7 += float(per_fc_value[i]) * float(per_fc_prop[i])
                    if name in df[(df['question_no'] == num + '_JYXTWBZR_PERSON_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df8 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_GDZCQC_Owner',
                                                         num + '_JYXTWBZR_PERSON_GDZCQC_PresentValue'])]
                        data8 = unstack_df(df8, 'question_no', 'answer_content', 'row_num')
                        if data8.shape[0] > 0:
                            list8 = data8[(data8[num + '_JYXTWBZR_PERSON_GDZCQC_PresentValue'] != '') &
                                          (data8[num + '_JYXTWBZR_PERSON_GDZCQC_Owner'] == name)][
                                num + '_JYXTWBZR_PERSON_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list8)):
                                value8 += float(list8[i])
                    if name in df[(df['question_no'] == num + '_FJYXTWBZR_PERSON_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df9 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_GDZCFC_Owner',
                                                         num + '_FJYXTWBZR_PERSON_GDZCFC_PresentPrice',
                                                         num + '_FJYXTWBZR_PERSON_GDZCFC_Ratio'])]
                        data9 = unstack_df(df9, 'question_no', 'answer_content', 'row_num')
                        if data9.shape[0] > 0:
                            perf_fc_value = data9[(data9[num + '_FJYXTWBZR_PERSON_GDZCFC_PresentPrice'] != '') &
                                                  (data9[num + '_FJYXTWBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_FJYXTWBZR_PERSON_GDZCFC_PresentPrice'].to_list()
                            perf_fc_prop = data9[(data9[num + '_FJYXTWBZR_PERSON_GDZCFC_Ratio'] != '') &
                                                 (data9[num + '_FJYXTWBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_FJYXTWBZR_PERSON_GDZCFC_Ratio'].to_list()
                            for i in range(len(perf_fc_value)):
                                value9 += float(perf_fc_value[i]) * float(perf_fc_prop[i])
                    if name in df[(df['question_no'] == num + '_FJYXTWBZR_PERSON_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df10 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_GDZCQC_Owner',
                                                          num + '_FJYXTWBZR_PERSON_GDZCQC_PresentValue'])]
                        data10 = unstack_df(df10, 'question_no', 'answer_content', 'row_num')
                        if data10.shape[0] > 0:
                            list10 = data10[(data10[num + '_FJYXTWBZR_PERSON_GDZCQC_PresentValue'] != '') &
                                            (data10[num + '_FJYXTWBZR_PERSON_GDZCQC_Owner'] == name)][
                                num + '_FJYXTWBZR_PERSON_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list10)):
                                value10 += float(list10[i])

                    asset_fixed_value = value1 + value2 + value3 + value4 + value5 + value6 + value7 + value8 + value9 + value10
                    asset_fixed += asset_fixed_value

            # 对外投资 = G模块 sum(企业资产  流动资产-对外投资:现值*B模块 实际持股份额+个人资产 流动资产-对外投资:现值)
            asset_investment = get_answer(df, num + '_JYXTWBZR_PERSON_LDZCDWTZ_PresentValue') + \
                               get_answer(df, num + '_FJYXTWBZR_PERSON_LDZCDWTZ_PresentValue') + \
                               get_answer(df, num + '_JYXTWBZR_COMPANY_LDZCDWTZ_PresentValue') * fundratio

            # 其他流动资产 = G模块 sum(企业资产 流动资产-其他：现值 * B3实际持股份额 + 个人资产 流动资产-股票/基金：现值 + 流动资产-其他：现值)
            asset_other_cash = get_answer(df, num + '_JYXTWBZR_PERSON_LDZCGPJJ_PresentValue') + \
                               get_answer(df, num + '_JYXTWBZR_PERSON_LDZCQT_PresentValue') + \
                               get_answer(df, num + '_FJYXTWBZR_PERSON_LDZCGPJJ_PresentValue') + \
                               get_answer(df, num + '_FJYXTWBZR_PERSON_LDZCQT_PresentValue') + \
                               get_answer(df, num + '_JYXTWBZR_COMPANY_LDZCQT_PresentValue') * fundratio

            # 总资产 = 所有资产子项相加
            asset_amt = asset_cash + asset_receivable + asset_stock + asset_prepayment + asset_fixed + asset_investment + asset_other_cash

            # 征信负债
            # 个人征信负债
            # 银行负债-经营性贷款
            df1 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_YHFZJYXDK_StartDate',
                                             num + '_JYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                                             num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'])]
            temp_df1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
            per_jybz_yh_jyxdk = 0
            if temp_df1.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark' in temp_df1.columns:
                temp_df1[
                    [num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanAmount', num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance']] = \
                temp_df1[[
                    num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanAmount',
                    num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df1[[num + '_JYXTWBZR_PERSON_YHFZJYXDK_StartDate', num + '_JYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                          num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark']] = \
                    temp_df1[[num + '_JYXTWBZR_PERSON_YHFZJYXDK_StartDate', num + '_JYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                              num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark']].fillna('')
                temp_df1['label'] = temp_df1.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZJYXDK_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZJYXDK_DueDate'], axis=1)
                temp_df1_1 = temp_df1[temp_df1[num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                           keep='first')
                per_jybz_yh_jyxdk = temp_df1_1[num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                    temp_df1[
                                        ~temp_df1[num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                                        num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df1.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark' not in temp_df1.columns:
                per_jybz_yh_jyxdk = get_answer(df, num + '_JYXTWBZR_PERSON_YHFZJYXDK_LoanBalance')
            # 非银行机构负债-经营性贷款
            df2 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_FYHFZJYXDK_StartDate',
                                             num + '_JYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                                             num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'])]
            temp_df2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
            per_jybz_fyh_jyxdk = 0
            if temp_df2.shape[0] > 0 and num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark' in temp_df2.columns:
                temp_df2[
                    [num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount', num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance']] = \
                temp_df2[[
                    num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount',
                    num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df2[[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_StartDate', num + '_JYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                          num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark']] = \
                    temp_df2[
                        [num + '_JYXTWBZR_PERSON_FYHFZJYXDK_StartDate', num + '_JYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                         num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark']].fillna('')
                temp_df2['label'] = temp_df2.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHFZJYXDK_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHFZJYXDK_DueDate'], axis=1)
                temp_df2_1 = temp_df2[temp_df2[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                            keep='first')
                per_jybz_fyh_jyxdk = temp_df2_1[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df2[
                                         ~temp_df2[num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                                         num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df2.shape[0] > 0 and num + '_JYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark' not in temp_df2.columns:
                per_jybz_fyh_jyxdk = get_answer(df, num + '_JYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance')
            # 银行负债-消费性贷款（除房贷、车贷）
            df3 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDK_StartDate',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'])]
            temp_df3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
            per_jybz_yh_xfxdk = 0
            if temp_df3.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark' in temp_df3.columns:
                temp_df3[
                    [num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanAmount', num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance']] = \
                temp_df3[[
                    num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanAmount',
                    num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df3[[num + '_JYXTWBZR_PERSON_YHFZXFXDK_StartDate', num + '_JYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                          num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark']] = \
                    temp_df3[[num + '_JYXTWBZR_PERSON_YHFZXFXDK_StartDate', num + '_JYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                              num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark']].fillna('')
                temp_df3['label'] = temp_df3.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZXFXDK_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZXFXDK_DueDate'], axis=1)
                temp_df3_1 = temp_df3[temp_df3[num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                           keep='first')
                per_jybz_yh_xfxdk = temp_df3_1[num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum() + \
                                    temp_df3[
                                        ~temp_df3[num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(['1', '2'])][
                                        num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df3.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark' not in temp_df3.columns:
                per_jybz_yh_xfxdk = get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXFXDK_LoanBalance')
            # 非银行机构负债-消费性贷款（除房贷、车贷）
            df4 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'])]
            temp_df4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
            per_jybz_fyh_xfxdk = 0
            if temp_df4.shape[0] > 0 and num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' in temp_df4.columns:
                temp_df4[[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                          num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance']] = temp_df4[[
                    num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                    num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df4[
                    [num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate', num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                     num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']] = \
                    temp_df4[
                        [num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate', num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                         num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']].fillna('')
                temp_df4['label'] = temp_df4.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate'], axis=1)
                temp_df4_1 = temp_df4[temp_df4[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                              keep='first')
                per_jybz_fyh_xfxdk = temp_df4_1[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df4[
                                         ~temp_df4[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                                             ['1', '2'])][
                                         num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df4.shape[0] > 0 and num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' not in temp_df4.columns:
                per_jybz_fyh_xfxdk = get_answer(df, num + '_JYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance')
            # 银行负债-消费性贷款（仅房贷、车贷）
            df5 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_StartDate',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                                             num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'])]
            temp_df5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
            per_jybz_yh_xfxdkfc = 0
            if temp_df5.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark' in temp_df5.columns:
                temp_df5[[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                          num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance']] = temp_df5[[
                    num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                    num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df5[[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                          num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark']] = \
                    temp_df5[
                        [num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                         num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df5['label'] = temp_df5.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_DueDate'], axis=1)
                temp_df5_1 = temp_df5[temp_df5[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                             keep='first')
                per_jybz_yh_xfxdkfc = temp_df5_1[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(float).sum() + \
                                      temp_df5[
                                          ~temp_df5[num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                                              ['1', '2'])][
                                          num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df5.shape[0] > 0 and num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark' not in temp_df5.columns:
                per_jybz_yh_xfxdkfc = get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance')
            # 非银行机构负债-消费性贷款（仅房贷、车贷）
            df6 = df[df['question_no'].isin([num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                                             num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'])]
            temp_df6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
            per_jybz_fyh_xfxdkfc = 0
            if temp_df6.shape[0] > 0 and num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' in temp_df6.columns:
                temp_df6[[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                          num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']] = temp_df6[[
                    num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                    num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df6[
                    [num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate', num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                     num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']] = \
                    temp_df6[[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                              num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                              num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df6['label'] = temp_df6.apply(
                    lambda x: x[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount'] + x[
                        num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate'] + x[
                                  num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate'], axis=1)
                temp_df6_1 = temp_df6[temp_df6[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                                keep='first')
                per_jybz_fyh_xfxdkfc = temp_df6_1[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(
                    float).sum() + temp_df6[
                                           ~temp_df6[num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                                               ['1', '2'])][
                                           num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df6.shape[
                0] > 0 and num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' not in temp_df6.columns:
                per_jybz_fyh_xfxdkfc = get_answer(df, num + '_JYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance')
            per_jybz_credit_debt = per_jybz_yh_jyxdk + \
                                   per_jybz_fyh_jyxdk + \
                                   per_jybz_yh_xfxdk + \
                                   per_jybz_fyh_xfxdk + \
                                   per_jybz_yh_xfxdkfc + \
                                   per_jybz_fyh_xfxdkfc + \
                                   max(get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXYK_UsedQuota') +
                                       get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXYK_OverdrawBalance'),
                                       get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXYK_HalfYearAvgUsedQuota') +
                                       get_answer(df, num + '_JYXTWBZR_PERSON_YHFZXYK_HalfYearAvgOverBalance'))

            # 个人征信负债
            # 银行负债-经营性贷款
            df7 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanAmount',
                                             num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance',
                                             num + '_FJYXTWBZR_PERSON_YHFZJYXDK_StartDate',
                                             num + '_FJYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                                             num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'])]
            temp_df7 = unstack_df(df7, 'question_no', 'answer_content', 'row_num')
            per_fjybz_yh_jyxdk = 0
            if temp_df7.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark' in temp_df7.columns:
                temp_df7[
                    [num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanAmount', num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance']] = \
                    temp_df7[[
                        num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanAmount',
                        num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df7[[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_StartDate', num + '_FJYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                          num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark']] = \
                    temp_df7[
                        [num + '_FJYXTWBZR_PERSON_YHFZJYXDK_StartDate', num + '_FJYXTWBZR_PERSON_YHFZJYXDK_DueDate',
                         num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark']].fillna('')
                temp_df7['label'] = temp_df7.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZJYXDK_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZJYXDK_DueDate'], axis=1)
                temp_df7_1 = temp_df7[temp_df7[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                            keep='first')
                per_fjybz_yh_jyxdk = temp_df7_1[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df7[
                                         ~temp_df7[num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(
                                             ['1', '2'])][
                                         num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df7.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZJYXDK_JointLoanMark' not in temp_df7.columns:
                per_fjybz_yh_jyxdk = get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZJYXDK_LoanBalance')
            # 非银行机构负债-经营性贷款
            df8 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount',
                                             num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance',
                                             num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_StartDate',
                                             num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                                             num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'])]
            temp_df8 = unstack_df(df8, 'question_no', 'answer_content', 'row_num')
            per_fjybz_fyh_jyxdk = 0
            if temp_df8.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark' in temp_df8.columns:
                temp_df8[
                    [num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount',
                     num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance']] = \
                    temp_df8[[
                        num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount',
                        num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df8[[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_StartDate', num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                          num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark']] = \
                    temp_df8[
                        [num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_StartDate', num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_DueDate',
                         num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark']].fillna('')
                temp_df8['label'] = temp_df8.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_DueDate'], axis=1)
                temp_df8_1 = temp_df8[temp_df8[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                             keep='first')
                per_fjybz_fyh_jyxdk = temp_df8_1[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                      temp_df8[
                                          ~temp_df8[num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(
                                              ['1', '2'])][
                                          num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df8.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_JointLoanMark' not in temp_df8.columns:
                per_fjybz_fyh_jyxdk = get_answer(df, num + '_FJYXTWBZR_PERSON_FYHFZJYXDK_LoanBalance')
            # 银行负债-消费性贷款（除房贷、车贷）
            df9 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanAmount',
                                             num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance',
                                             num + '_FJYXTWBZR_PERSON_YHFZXFXDK_StartDate',
                                             num + '_FJYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                                             num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'])]
            temp_df9 = unstack_df(df9, 'question_no', 'answer_content', 'row_num')
            per_fjybz_yh_xfxdk = 0
            if temp_df9.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark' in temp_df9.columns:
                temp_df9[
                    [num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanAmount', num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance']] = \
                    temp_df9[[
                        num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanAmount',
                        num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df9[[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_StartDate', num + '_FJYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                          num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark']] = \
                    temp_df9[
                        [num + '_FJYXTWBZR_PERSON_YHFZXFXDK_StartDate', num + '_FJYXTWBZR_PERSON_YHFZXFXDK_DueDate',
                         num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark']].fillna('')
                temp_df9['label'] = temp_df9.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZXFXDK_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZXFXDK_DueDate'], axis=1)
                temp_df9_1 = temp_df9[temp_df9[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                            keep='first')
                per_fjybz_yh_xfxdk = temp_df9_1[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df9[
                                         ~temp_df9[num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(
                                             ['1', '2'])][
                                         num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df9.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZXFXDK_JointLoanMark' not in temp_df9.columns:
                per_fjybz_yh_xfxdk = get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXFXDK_LoanBalance')
            # 非银行机构负债-消费性贷款（除房贷、车贷）
            df10 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'])]
            temp_df10 = unstack_df(df10, 'question_no', 'answer_content', 'row_num')
            per_fjybz_fyh_xfxdk = 0
            if temp_df10.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' in temp_df10.columns:
                temp_df10[[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                           num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance']] = temp_df10[[
                    num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                    num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df10[
                    [num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate', num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                     num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']] = \
                    temp_df10[
                        [num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate',
                         num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate',
                         num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']].fillna('')
                temp_df10['label'] = temp_df10.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_DueDate'], axis=1)
                temp_df10_1 = temp_df10[temp_df10[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                               keep='first')
                per_fjybz_fyh_xfxdk = temp_df10_1[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(
                    float).sum() + \
                                      temp_df10[
                                          ~temp_df10[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                                              ['1', '2'])][
                                          num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df10.shape[
                0] > 0 and num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' not in temp_df10.columns:
                per_fjybz_fyh_xfxdk = get_answer(df, num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDK_LoanBalance')
            # 银行负债-消费性贷款（仅房贷、车贷）
            df11 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                                              num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance',
                                              num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_StartDate',
                                              num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                                              num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'])]
            temp_df11 = unstack_df(df11, 'question_no', 'answer_content', 'row_num')
            per_fjybz_yh_xfxdkfc = 0
            if temp_df11.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark' in temp_df11.columns:
                temp_df11[[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                           num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance']] = temp_df11[[
                    num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                    num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df11[
                    [num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                     num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark']] = \
                    temp_df11[
                        [num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_DueDate',
                         num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df11['label'] = temp_df11.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_DueDate'], axis=1)
                temp_df11_1 = temp_df11[temp_df11[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                              keep='first')
                per_fjybz_yh_xfxdkfc = temp_df11_1[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(
                    float).sum() + \
                                       temp_df11[
                                           ~temp_df11[num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                                               ['1', '2'])][
                                           num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df11.shape[
                0] > 0 and num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_JointLoanMark' not in temp_df11.columns:
                per_fjybz_yh_xfxdkfc = get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXFXDKFC_LoanBalance')
            # 非银行机构负债-消费性贷款（仅房贷、车贷）
            df12 = df[df['question_no'].isin([num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                                              num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'])]
            temp_df12 = unstack_df(df12, 'question_no', 'answer_content', 'row_num')
            per_fjybz_fyh_xfxdkfc = 0
            if temp_df12.shape[0] > 0 and num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' in temp_df12.columns:
                temp_df12[[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                           num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']] = temp_df12[[
                    num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                    num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df12[
                    [num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                     num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                     num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']] = \
                    temp_df12[[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                               num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                               num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df12['label'] = temp_df12.apply(
                    lambda x: x[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount'] + x[
                        num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_StartDate'] + x[
                                  num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_DueDate'], axis=1)
                temp_df12_1 = temp_df12[temp_df12[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates(
                    'label',
                    keep='first')
                per_fjybz_fyh_xfxdkfc = temp_df12_1[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(
                    float).sum() + temp_df12[
                                            ~temp_df12[num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                                                ['1', '2'])][
                                            num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df12.shape[
                0] > 0 and num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' not in temp_df12.columns:
                per_fjybz_fyh_xfxdkfc = get_answer(df, num + '_FJYXTWBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance')
            per_fjybz_credit_debt = per_fjybz_yh_jyxdk + \
                                    per_fjybz_fyh_jyxdk + \
                                    per_fjybz_yh_xfxdk + \
                                    per_fjybz_fyh_xfxdk + \
                                    per_fjybz_yh_xfxdkfc + \
                                    per_fjybz_fyh_xfxdkfc + \
                                    max(get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXYK_UsedQuota') +
                                        get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXYK_OverdrawBalance'),
                                        get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXYK_HalfYearAvgUsedQuota') +
                                        get_answer(df, num + '_FJYXTWBZR_PERSON_YHFZXYK_HalfYearAvgOverBalance'))
            per_credit_debt = per_jybz_credit_debt + per_fjybz_credit_debt

            # 企业征信负债
            com_debt_bh = 0
            com_debt_bh_bal_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZYHBH_LoanBalance'][
                'answer_content'].to_list()
            com_debt_bh_prop_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZYHBH_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_bh_bal_lst) > 0 and len(com_debt_bh_prop_lst) > 0:
                com_debt_bh_bal = ['0' if x is None or x == '' else x for x in com_debt_bh_bal_lst]
                com_debt_bh_prop = ['0' if x is None or x == '' else x for x in com_debt_bh_prop_lst]
                for i in range(len(com_debt_bh_bal)):
                    com_debt_bh += float(com_debt_bh_bal[i]) * (1 - float(com_debt_bh_prop[i]))
            com_debt_hp = 0
            com_debt_hp_bal_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZYHCDHP_LoanBalance'][
                'answer_content'].to_list()
            com_debt_hp_prop_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZYHCDHP_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_hp_bal_lst) > 0 and len(com_debt_hp_prop_lst) > 0:
                com_debt_hp_bal = ['0' if x is None or x == '' else x for x in com_debt_hp_bal_lst]
                com_debt_hp_prop = ['0' if x is None or x == '' else x for x in com_debt_hp_prop_lst]
                for i in range(len(com_debt_hp_bal)):
                    com_debt_hp += float(com_debt_hp_bal[i]) * (1 - float(com_debt_hp_prop[i]))
            com_debt_xyz = 0
            com_debt_xyz_bal_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZXYZ_LoanBalance'][
                'answer_content'].to_list()
            com_debt_xyz_prop_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZXYZ_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_xyz_bal_lst) > 0 and len(com_debt_xyz_prop_lst) > 0:
                com_debt_xyz_bal = ['0' if x is None or x == '' else x for x in com_debt_xyz_bal_lst]
                com_debt_xyz_prop = ['0' if x is None or x == '' else x for x in com_debt_xyz_prop_lst]
                for i in range(len(com_debt_xyz_bal)):
                    com_debt_xyz += float(com_debt_xyz_bal[i]) * (1 - float(com_debt_xyz_prop[i]))
            com_debt_qt = 0
            com_debt_qt_bal_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZQT_LoanBalance'][
                'answer_content'].to_list()
            com_debt_qt_prop_lst = df[df['question_no'] == num + '_JYXTWBZR_COMPANY_ZXFZQT_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_qt_bal_lst) > 0 and len(com_debt_qt_prop_lst) > 0:
                com_debt_qt_bal = ['0' if x is None or x == '' else x for x in com_debt_qt_bal_lst]
                com_debt_qt_prop = ['0' if x is None or x == '' else x for x in com_debt_qt_prop_lst]
                for i in range(len(com_debt_qt_bal)):
                    com_debt_qt += float(com_debt_qt_bal[i]) * (1 - float(com_debt_qt_prop[i]))
            com_credit_debt = get_answer(df, num + '_JYXTWBZR_COMPANY_ZXFZZCQJK_LoanBalance') + \
                              get_answer(df, num + '_JYXTWBZR_COMPANY_ZXFZDQJK_LoanBalance') + \
                              get_answer(df, num + '_JYXTWBZR_COMPANY_ZXFZXHTZ_LoanBalance') + \
                              com_debt_bh + com_debt_hp + com_debt_xyz + com_debt_qt
            credit_debt = per_credit_debt + com_credit_debt

            # 对外担保负债
            external_guar = get_answer(df, num + '_JYXTWBZR_PERSON_QTFZDWDB_GuaranteeBalance') + \
                            get_answer(df, num + '_FJYXTWBZR_PERSON_QTFZDWDB_GuaranteeBalance') + \
                            get_answer(df, num + '_JYXTWBZR_COMPANY_QTFZDWDB_GuaranteeBalance') * fundratio

            # 应付账款负债
            payable_debt = get_answer(df, num + '_JYXTWBZR_COMPANY_JYXFZYFZK_PayAmount') * fundratio

            # 预收账款负债
            prereceive_debt = get_answer(df, num + '_JYXTWBZR_COMPANY_JYXFZYSZK_AdvanceBalance') * fundratio

            # 其他负债
            other_debt = get_answer(df, num + '_JYXTWBZR_PERSON_QTFZ_DebtBalance') + \
                         get_answer(df, num + '_FJYXTWBZR_PERSON_QTFZ_DebtBalance') + \
                         get_answer(df, num + '_JYXTWBZR_COMPANY_QTFZ_DebtBalance') * fundratio

            debt_amt = credit_debt + external_guar * 0.5 + payable_debt + prereceive_debt + other_debt
            main_guar_debt_asset_ratio = round(debt_amt / asset_amt, 6) if asset_amt > 0 else 1
            # 净资产=总资产-总负债, 复用调查报告 资产负债表”所有者权益“
            self.variables['main_guar_debt_asset_ratio'] = main_guar_debt_asset_ratio

    def _guar_dy_rule(self, df, num):
        if df.shape[0] > 0:
            fundratio = 1 if df[(df['question_no'] == num + '_DYBZR_practiceholdingRatio') &
                                (df['answer_content'] == '')].shape[0] > 0 \
                else get_answer(df, num + '_DYBZR_practiceholdingRatio')
            # 保证人与借款人的关系 父母、子女，不要求净资产是借款金额2倍
            guarantor_relationship = \
            df[df['question_no'] == num + '_DYBZR_GuarantorRelationship']['answer_content'].to_list()[0]
            self.variables[
                'guarantor_relationship'] = 0 if guarantor_relationship == "父母" or guarantor_relationship == "子女" else 1
            # 货币资金 = 个人资产 流动资产-货币资金：近6个月日均 + 企业资产 经营性流动资产-货币资金：近6个月日均*B模块 实际持股份额
            asset_cash = get_answer(df, num + '_DYBZR_PERSON_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, num + '_DYBZR_COMPANY_JYXLDZCHBZJ_HalfYearDayAvg') * fundratio

            # 应收账款 = G模块 sum(企业资产 经营性流动资产-应收账款：现值 *B模块 实际持股份额)
            asset_receivable = get_answer(df, num + '_DYBZR_COMPANY_JYXLDZCYSZK_PresentValue') * fundratio

            # 存货 = G模块 sum(企业资产 经营性流动资产-存货：现值*B模块 实际持股份额)
            asset_stock = get_answer(df, num + '_DYBZR_COMPANY_JYXLDZCCH_PresentValue') * fundratio

            # 预付账款 = G模块 sum(经营性流动资产-预付账款（含项目保证金）：现值)*B模块 实际持股份额)
            asset_prepayment = get_answer(df, num + '_DYBZR_COMPANY_JYXLDZCYFZK_PresentValue') * fundratio

            # 固定资产 = G模块 sum(公司资产【固定资产-土地：所占比例*现值 + 固定资产-厂房：所占比例*现值 + 固定资产-房产：所占比例*现值 +
            # 固定资产-设备：现值 + 固定资产-车辆：现值 + 固定资产-其他：现值）】*("产权人"对应的实际持股份额)+
            # 个人资产【固定资产-房产(含自建房(有产证))：所占比例*现值 + 固定资产-汽车：现值 】)
            query_data = self.full_msg['strategyParam']['queryData']
            cus_no = self.origin_data['cusNo']
            app_no = self.full_msg['strategyParam']['operaNo']
            basic_share_df = check_fundratio(app_no, cus_no)
            target_list = []
            for data in query_data:
                types = data.get("surveyType")
                name = data.get("name") if types == num else ''
                # name = data.get("name")
                target_list.append(name)
            asset_fixed = 0
            for data in query_data:
                name = data.get("name")
                user_type = data.get("userType")
                relation = data.get('relation')
                g_enum = data.get("guarantorRelEnum")
                # fund_ratio = data.get("fundratio") if user_type == 'COMPANY' and relation == 'GUARANTOR' and data.get("fundratio") is not None else 0
                value1 = 0
                value2 = 0
                value3 = 0
                value4 = 0
                value5 = 0
                value6 = 0
                value7 = 0
                value8 = 0
                fund_ratio = 0
                if relation == 'GUARANTOR':
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCTD_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df1 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCTD_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCTD_PresentPrice',
                                                         num + '_DYBZR_COMPANY_GDZCTD_Ratio'])]
                        data1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
                        if data1.shape[0] > 0:
                            com_td_value = data1[(data1[num + '_DYBZR_COMPANY_GDZCTD_PresentPrice'] != '') &
                                                 (data1[num + '_DYBZR_COMPANY_GDZCTD_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCTD_PresentPrice'].to_list()
                            com_td_prop = data1[(data1[num + '_DYBZR_COMPANY_GDZCTD_Ratio'] != '') &
                                                (data1[num + '_DYBZR_COMPANY_GDZCTD_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCTD_Ratio'].to_list()
                            for i in range(len(com_td_value)):
                                value1 += float(com_td_value[i]) * float(com_td_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCCF_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df2 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCCF_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCCF_PresentPrice',
                                                         num + '_DYBZR_COMPANY_GDZCCF_Ratio'])]
                        data2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
                        if data2.shape[0] > 0:
                            com_cf_value = data2[(data2[num + '_DYBZR_COMPANY_GDZCCF_PresentPrice'] != '') &
                                                 (data2[num + '_DYBZR_COMPANY_GDZCCF_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCCF_PresentPrice'].to_list()
                            com_cf_prop = data2[(data2[num + '_DYBZR_COMPANY_GDZCCF_Ratio'] != '') &
                                                (data2[num + '_DYBZR_COMPANY_GDZCCF_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCCF_Ratio'].to_list()
                            for i in range(len(com_cf_value)):
                                value2 += float(com_cf_value[i]) * float(com_cf_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df3 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCFC_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCFC_PresentPrice',
                                                         num + '_DYBZR_COMPANY_GDZCFC_Ratio'])]
                        data3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
                        if data3.shape[0] > 0:
                            com_fc_value = data3[(data3[num + '_DYBZR_COMPANY_GDZCFC_PresentPrice'] != '') &
                                                 (data3[num + '_DYBZR_COMPANY_GDZCFC_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCFC_PresentPrice'].to_list()
                            com_fc_prop = data3[(data3[num + '_DYBZR_COMPANY_GDZCFC_Ratio'] != '') &
                                                (data3[num + '_DYBZR_COMPANY_GDZCFC_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCFC_Ratio'].to_list()
                            for i in range(len(com_fc_value)):
                                value3 += float(com_fc_value[i]) * float(com_fc_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCSB_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df4 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCSB_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCSB_PresentValue'])]
                        data4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
                        if data4.shape[0] > 0:
                            list4 = data4[(data4[num + '_DYBZR_COMPANY_GDZCSB_PresentValue'] != '') &
                                          (data4[num + '_DYBZR_COMPANY_GDZCSB_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCSB_PresentValue'].to_list()
                            for i in range(len(list4)):
                                value4 += float(list4[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df5 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCQC_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCQC_PresentValue'])]
                        data5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
                        if data5.shape[0] > 0:
                            list5 = data5[(data5[num + '_DYBZR_COMPANY_GDZCQC_PresentValue'] != '') &
                                          (data5[num + '_DYBZR_COMPANY_GDZCQC_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list5)):
                                value5 += float(list5[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_COMPANY_GDZCQT_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if g_enum == 'G0' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df6 = df[df['question_no'].isin([num + '_DYBZR_COMPANY_GDZCQT_Owner',
                                                         num + '_DYBZR_COMPANY_GDZCQT_PresentValue'])]
                        data6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
                        if data6.shape[0] > 0:
                            list6 = data6[(data6[num + '_DYBZR_COMPANY_GDZCQT_PresentValue'] != '') &
                                          (data6[num + '_DYBZR_COMPANY_GDZCQT_Owner'] == name)][
                                num + '_DYBZR_COMPANY_GDZCQT_PresentValue'].to_list()
                            for i in range(len(list6)):
                                value6 += float(list6[i]) * fund_ratio
                    if name in df[(df['question_no'] == num + '_DYBZR_PERSON_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df7 = df[df['question_no'].isin([num + '_DYBZR_PERSON_GDZCFC_Owner',
                                                         num + '_DYBZR_PERSON_GDZCFC_PresentPrice',
                                                         num + '_DYBZR_PERSON_GDZCFC_Ratio'])]
                        data7 = unstack_df(df7, 'question_no', 'answer_content', 'row_num')
                        if data7.shape[0] > 0:
                            per_fc_value = data7[(data7[num + '_DYBZR_PERSON_GDZCFC_PresentPrice'] != '') &
                                                 (data7[num + '_DYBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_DYBZR_PERSON_GDZCFC_PresentPrice'].to_list()
                            per_fc_prop = data7[(data7[num + '_DYBZR_PERSON_GDZCFC_Ratio'] != '') &
                                                (data7[num + '_DYBZR_PERSON_GDZCFC_Owner'] == name)][
                                num + '_DYBZR_PERSON_GDZCFC_Ratio'].to_list()
                            for i in range(len(per_fc_value)):
                                value7 += float(per_fc_value[i]) * float(per_fc_prop[i])
                    if name in df[(df['question_no'] == num + '_DYBZR_PERSON_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df8 = df[df['question_no'].isin([num + '_DYBZR_PERSON_GDZCQC_Owner',
                                                         num + '_DYBZR_PERSON_GDZCQC_PresentValue'])]
                        data8 = unstack_df(df8, 'question_no', 'answer_content', 'row_num')
                        if data8.shape[0] > 0:
                            list8 = data8[(data8[num + '_DYBZR_PERSON_GDZCQC_PresentValue'] != '') &
                                          (data8[num + '_DYBZR_PERSON_GDZCQC_Owner'] == name)][
                                num + '_DYBZR_PERSON_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list8)):
                                value8 += float(list8[i])
                    asset_fixed_value = value1 + value2 + value3 + value4 + value5 + value6 + value7 + value8
                    asset_fixed += asset_fixed_value

            # 对外投资 = G模块 sum(企业资产  流动资产-对外投资:现值*B模块 实际持股份额+个人资产 流动资产-对外投资:现值)
            asset_investment = get_answer(df, num + '_DYBZR_PERSON_LDZCDWTZ_PresentValue') + \
                               get_answer(df, num + '_DYBZR_COMPANY_LDZCDWTZ_PresentValue') * fundratio

            # 其他流动资产 = G模块 sum(企业资产 流动资产-其他：现值 * B3实际持股份额 + 个人资产 流动资产-股票/基金：现值 + 流动资产-其他：现值)
            asset_other_cash = get_answer(df, num + '_DYBZR_PERSON_LDZCGPJJ_PresentValue') + \
                               get_answer(df, num + '_DYBZR_PERSON_LDZCQT_PresentValue') + \
                               get_answer(df, num + '_DYBZR_COMPANY_LDZCQT_PresentValue') * fundratio

            # 总资产 = 所有资产子项相加
            asset_amt = asset_cash + asset_receivable + asset_stock + asset_prepayment + asset_fixed + asset_investment + asset_other_cash

            # 征信负债
            # 个人征信负债
            # 银行负债-经营性贷款
            df1 = df[df['question_no'].isin([num + '_DYBZR_PERSON_YHFZJYXDK_LoanAmount',
                                             num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance',
                                             num + '_DYBZR_PERSON_YHFZJYXDK_StartDate',
                                             num + '_DYBZR_PERSON_YHFZJYXDK_DueDate',
                                             num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark'])]
            temp_df1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
            per_dybz_yh_jyxdk = 0
            if temp_df1.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark' in temp_df1.columns:
                temp_df1[[num + '_DYBZR_PERSON_YHFZJYXDK_LoanAmount', num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance']] = \
                    temp_df1[[
                        num + '_DYBZR_PERSON_YHFZJYXDK_LoanAmount',
                        num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance']].replace(
                        np.nan, '0').replace('', '0')
                temp_df1[[num + '_DYBZR_PERSON_YHFZJYXDK_StartDate', num + '_DYBZR_PERSON_YHFZJYXDK_DueDate',
                          num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark']] = \
                    temp_df1[[num + '_DYBZR_PERSON_YHFZJYXDK_StartDate', num + '_DYBZR_PERSON_YHFZJYXDK_DueDate',
                              num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark']].fillna('')
                temp_df1['label'] = temp_df1.apply(
                    lambda x: x[num + '_DYBZR_PERSON_YHFZJYXDK_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_YHFZJYXDK_StartDate'] + x[
                                  num + '_DYBZR_PERSON_YHFZJYXDK_DueDate'], axis=1)
                temp_df1_1 = temp_df1[temp_df1[num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                        keep='first')
                per_dybz_yh_jyxdk = temp_df1_1[num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                    temp_df1[
                                        ~temp_df1[num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark'].isin(
                                            ['1', '2'])][
                                        num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df1.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZJYXDK_JointLoanMark' not in temp_df1.columns:
                per_dybz_yh_jyxdk = get_answer(df, num + '_DYBZR_PERSON_YHFZJYXDK_LoanBalance')
            # 非银行机构负债-经营性贷款
            df2 = df[df['question_no'].isin([num + '_DYBZR_PERSON_FYHFZJYXDK_LoanAmount',
                                             num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance',
                                             num + '_DYBZR_PERSON_FYHFZJYXDK_StartDate',
                                             num + '_DYBZR_PERSON_FYHFZJYXDK_DueDate',
                                             num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark'])]
            temp_df2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
            per_dybz_fyh_jyxdk = 0
            if temp_df2.shape[0] > 0 and num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark' in temp_df2.columns:
                temp_df2[
                    [num + '_DYBZR_PERSON_FYHFZJYXDK_LoanAmount', num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance']] = \
                    temp_df2[[
                        num + '_DYBZR_PERSON_FYHFZJYXDK_LoanAmount',
                        num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df2[[num + '_DYBZR_PERSON_FYHFZJYXDK_StartDate', num + '_DYBZR_PERSON_FYHFZJYXDK_DueDate',
                          num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark']] = \
                    temp_df2[[num + '_DYBZR_PERSON_FYHFZJYXDK_StartDate', num + '_DYBZR_PERSON_FYHFZJYXDK_DueDate',
                              num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark']].fillna('')
                temp_df2['label'] = temp_df2.apply(
                    lambda x: x[num + '_DYBZR_PERSON_FYHFZJYXDK_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_FYHFZJYXDK_StartDate'] + x[
                                  num + '_DYBZR_PERSON_FYHFZJYXDK_DueDate'], axis=1)
                temp_df2_1 = temp_df2[temp_df2[num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                         keep='first')
                per_dybz_fyh_jyxdk = temp_df2_1[num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df2[
                                         ~temp_df2[num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark'].isin(
                                             ['1', '2'])][
                                         num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance'].astype(float).sum()
            elif temp_df2.shape[0] > 0 and num + '_DYBZR_PERSON_FYHFZJYXDK_JointLoanMark' not in temp_df2.columns:
                per_dybz_fyh_jyxdk = get_answer(df, num + '_DYBZR_PERSON_FYHFZJYXDK_LoanBalance')
            # 银行负债-消费性贷款（除房贷、车贷）
            df3 = df[df['question_no'].isin([num + '_DYBZR_PERSON_YHFZXFXDK_LoanAmount',
                                             num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance',
                                             num + '_DYBZR_PERSON_YHFZXFXDK_StartDate',
                                             num + '_DYBZR_PERSON_YHFZXFXDK_DueDate',
                                             num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark'])]
            temp_df3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
            per_dybz_yh_xfxdk = 0
            if temp_df3.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark' in temp_df3.columns:
                temp_df3[[num + '_DYBZR_PERSON_YHFZXFXDK_LoanAmount', num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance']] = \
                    temp_df3[[
                        num + '_DYBZR_PERSON_YHFZXFXDK_LoanAmount',
                        num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance']].replace(
                        np.nan, '0').replace('', '0')
                temp_df3[[num + '_DYBZR_PERSON_YHFZXFXDK_StartDate', num + '_DYBZR_PERSON_YHFZXFXDK_DueDate',
                          num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark']] = \
                    temp_df3[[num + '_DYBZR_PERSON_YHFZXFXDK_StartDate', num + '_DYBZR_PERSON_YHFZXFXDK_DueDate',
                              num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark']].fillna('')
                temp_df3['label'] = temp_df3.apply(
                    lambda x: x[num + '_DYBZR_PERSON_YHFZXFXDK_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_YHFZXFXDK_StartDate'] + x[
                                  num + '_DYBZR_PERSON_YHFZXFXDK_DueDate'], axis=1)
                temp_df3_1 = temp_df3[temp_df3[num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                        keep='first')
                per_dybz_yh_xfxdk = temp_df3_1[num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum() + \
                                    temp_df3[
                                        ~temp_df3[num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark'].isin(
                                            ['1', '2'])][
                                        num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df3.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZXFXDK_JointLoanMark' not in temp_df3.columns:
                per_dybz_yh_xfxdk = get_answer(df, num + '_DYBZR_PERSON_YHFZXFXDK_LoanBalance')
            # 非银行机构负债-消费性贷款（除房贷、车贷）
            df4 = df[df['question_no'].isin([num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDK_StartDate',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDK_DueDate',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'])]
            temp_df4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
            per_dybz_fyh_xfxdk = 0
            if temp_df4.shape[0] > 0 and num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' in temp_df4.columns:
                temp_df4[
                    [num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanAmount', num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance']] = \
                    temp_df4[[
                        num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanAmount',
                        num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df4[[num + '_DYBZR_PERSON_FYHJGFZXFXDK_StartDate', num + '_DYBZR_PERSON_FYHJGFZXFXDK_DueDate',
                          num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']] = \
                    temp_df4[
                        [num + '_DYBZR_PERSON_FYHJGFZXFXDK_StartDate', num + '_DYBZR_PERSON_FYHJGFZXFXDK_DueDate',
                         num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark']].fillna('')
                temp_df4['label'] = temp_df4.apply(
                    lambda x: x[num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_FYHJGFZXFXDK_StartDate'] + x[
                                  num + '_DYBZR_PERSON_FYHJGFZXFXDK_DueDate'], axis=1)
                temp_df4_1 = temp_df4[temp_df4[num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                           keep='first')
                per_dybz_fyh_xfxdk = temp_df4_1[num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(float).sum() + \
                                     temp_df4[
                                         ~temp_df4[num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark'].isin(
                                             ['1', '2'])][
                                         num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance'].astype(float).sum()
            elif temp_df4.shape[0] > 0 and num + '_DYBZR_PERSON_FYHJGFZXFXDK_JointLoanMark' not in temp_df4.columns:
                per_dybz_fyh_xfxdk = get_answer(df, num + '_DYBZR_PERSON_FYHJGFZXFXDK_LoanBalance')
            # 银行负债-消费性贷款（仅房贷、车贷）
            df5 = df[df['question_no'].isin([num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                                             num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance',
                                             num + '_DYBZR_PERSON_YHFZXFXDKFC_StartDate',
                                             num + '_DYBZR_PERSON_YHFZXFXDKFC_DueDate',
                                             num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark'])]
            temp_df5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
            per_dybz_yh_xfxdkfc = 0
            if temp_df5.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark' in temp_df5.columns:
                temp_df5[
                    [num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanAmount', num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance']] = \
                    temp_df5[[
                        num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanAmount',
                        num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df5[[num + '_DYBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_DYBZR_PERSON_YHFZXFXDKFC_DueDate',
                          num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark']] = \
                    temp_df5[[num + '_DYBZR_PERSON_YHFZXFXDKFC_StartDate', num + '_DYBZR_PERSON_YHFZXFXDKFC_DueDate',
                              num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df5['label'] = temp_df5.apply(
                    lambda x: x[num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_YHFZXFXDKFC_StartDate'] + x[
                                  num + '_DYBZR_PERSON_YHFZXFXDKFC_DueDate'], axis=1)
                temp_df5_1 = temp_df5[temp_df5[num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                          keep='first')
                per_dybz_yh_xfxdkfc = temp_df5_1[num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(float).sum() + \
                                      temp_df5[
                                          ~temp_df5[num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark'].isin(
                                              ['1', '2'])][
                                          num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df5.shape[0] > 0 and num + '_DYBZR_PERSON_YHFZXFXDKFC_JointLoanMark' not in temp_df5.columns:
                per_dybz_yh_xfxdkfc = get_answer(df, num + '_DYBZR_PERSON_YHFZXFXDKFC_LoanBalance')
            # 非银行机构负债-消费性贷款（仅房贷、车贷）
            df6 = df[df['question_no'].isin([num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_StartDate',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                                             num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'])]
            temp_df6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
            per_dybz_fyh_xfxdkfc = 0
            if temp_df6.shape[0] > 0 and num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' in temp_df6.columns:
                temp_df6[[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                          num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']] = temp_df6[[
                    num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount',
                    num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df6[
                    [num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_StartDate', num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                     num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']] = \
                    temp_df6[
                        [num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_StartDate', num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_DueDate',
                         num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
                temp_df6['label'] = temp_df6.apply(
                    lambda x: x[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanAmount'] + x[
                        num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'] + x[
                                  num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_StartDate'] + x[
                                  num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_DueDate'], axis=1)
                temp_df6_1 = temp_df6[temp_df6[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                    ['1', '2'])].sort_values(
                    by=[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label',
                                                                                                             keep='first')
                per_dybz_fyh_xfxdkfc = temp_df6_1[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(
                    float).sum() + \
                                       temp_df6[
                                           ~temp_df6[num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                                               ['1', '2'])][
                                           num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum()
            elif temp_df6.shape[0] > 0 and num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_JointLoanMark' not in temp_df6.columns:
                per_dybz_fyh_xfxdkfc = get_answer(df, num + '_DYBZR_PERSON_FYHJGFZXFXDKFC_LoanBalance')
            per_credit_debt = per_dybz_yh_jyxdk + \
                              per_dybz_fyh_jyxdk + \
                              per_dybz_yh_xfxdk + \
                              per_dybz_fyh_xfxdk + \
                              per_dybz_yh_xfxdkfc + \
                              per_dybz_fyh_xfxdkfc + \
                              max(get_answer(df, num + '_DYBZR_PERSON_YHFZXYK_UsedQuota') +
                                  get_answer(df, num + '_DYBZR_PERSON_YHFZXYK_OverdrawBalance'),
                                  get_answer(df, num + '_DYBZR_PERSON_YHFZXYK_HalfYearAvgUsedQuota') +
                                  get_answer(df, num + '_DYBZR_PERSON_YHFZXYK_HalfYearAvgOverBalance'))

            # 企业征信负债
            com_debt_bh = 0
            com_debt_bh_bal_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZYHBH_LoanBalance'][
                'answer_content'].to_list()
            com_debt_bh_prop_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZYHBH_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_bh_bal_lst) > 0 and len(com_debt_bh_prop_lst) > 0:
                com_debt_bh_bal = ['0' if x is None or x == '' else x for x in com_debt_bh_bal_lst]
                com_debt_bh_prop = ['0' if x is None or x == '' else x for x in com_debt_bh_prop_lst]
                for i in range(len(com_debt_bh_bal)):
                    com_debt_bh += float(com_debt_bh_bal[i]) * (1 - float(com_debt_bh_prop[i]))
            com_debt_hp = 0
            com_debt_hp_bal_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZYHCDHP_LoanBalance'][
                'answer_content'].to_list()
            com_debt_hp_prop_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZYHCDHP_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_hp_bal_lst) > 0 and len(com_debt_hp_prop_lst) > 0:
                com_debt_hp_bal = ['0' if x is None or x == '' else x for x in com_debt_hp_bal_lst]
                com_debt_hp_prop = ['0' if x is None or x == '' else x for x in com_debt_hp_prop_lst]
                for i in range(len(com_debt_hp_bal)):
                    com_debt_hp += float(com_debt_hp_bal[i]) * (1 - float(com_debt_hp_prop[i]))
            com_debt_xyz = 0
            com_debt_xyz_bal_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZXYZ_LoanBalance'][
                'answer_content'].to_list()
            com_debt_xyz_prop_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZXYZ_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_xyz_bal_lst) > 0 and len(com_debt_xyz_prop_lst) > 0:
                com_debt_xyz_bal = ['0' if x is None or x == '' else x for x in com_debt_xyz_bal_lst]
                com_debt_xyz_prop = ['0' if x is None or x == '' else x for x in com_debt_xyz_prop_lst]
                for i in range(len(com_debt_xyz_bal)):
                    com_debt_xyz += float(com_debt_xyz_bal[i]) * (1 - float(com_debt_xyz_prop[i]))
            com_debt_qt = 0
            com_debt_qt_bal_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZQT_LoanBalance'][
                'answer_content'].to_list()
            com_debt_qt_prop_lst = df[df['question_no'] == num + '_DYBZR_COMPANY_ZXFZQT_MarginRatio'][
                'answer_content'].to_list()
            if len(com_debt_qt_bal_lst) > 0 and len(com_debt_qt_prop_lst) > 0:
                com_debt_qt_bal = ['0' if x is None or x == '' else x for x in com_debt_qt_bal_lst]
                com_debt_qt_prop = ['0' if x is None or x == '' else x for x in com_debt_qt_prop_lst]
                for i in range(len(com_debt_qt_bal)):
                    com_debt_qt += float(com_debt_qt_bal[i]) * (1 - float(com_debt_qt_prop[i]))
            com_credit_debt = get_answer(df, num + '_DYBZR_COMPANY_ZXFZZCQJK_LoanBalance') + \
                              get_answer(df, num + '_DYBZR_COMPANY_ZXFZDQJK_LoanBalance') + \
                              get_answer(df, num + '_DYBZR_COMPANY_ZXFZXHTZ_LoanBalance') + \
                              com_debt_bh + com_debt_hp + com_debt_xyz + com_debt_qt
            credit_debt = per_credit_debt + com_credit_debt

            # 对外担保负债
            external_guar = get_answer(df, num + '_DYBZR_PERSON_QTFZDWDB_GuaranteeBalance') + \
                            get_answer(df, num + '_DYBZR_COMPANY_QTFZDWDB_GuaranteeBalance') * fundratio

            # 应付账款负债
            payable_debt = get_answer(df, num + '_DYBZR_COMPANY_JYXFZYFZK_PayAmount') * fundratio

            # 预收账款负债
            prereceive_debt = get_answer(df, num + '_DYBZR_COMPANY_JYXFZYSZK_AdvanceBalance') * fundratio

            # 其他负债
            other_debt = get_answer(df, num + '_DYBZR_PERSON_QTFZ_DebtBalance') + \
                         get_answer(df, num + '_DYBZR_COMPANY_QTFZ_DebtBalance') * fundratio

            debt_amt = credit_debt + external_guar * 0.5 + payable_debt + prereceive_debt + other_debt
            guar_dy_net_asset = asset_amt - debt_amt
            self.variables['guar_dy_net_asset'] = guar_dy_net_asset

    def transform(self):
        # 入参list记录哪些保证人已计算过，出参需要返回本次计算的是哪个保证人
        # self._basic_df()
        self._guar_variables()
