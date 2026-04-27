from util.mysql_reader import sql_to_df
from mapping.tranformer import Transformer, get_answer, unstack_df
import json


class T00002(Transformer):
    """
    个人征信指标清洗，每个主体一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            "no_loan": 0,
            "loan_principal_overdue_cnt": 0,
            "public_sum_count": 0,
            "loan_fiveLevel_a_level_cnt": 0,
            "business_loan_average_overdue_cnt": 0,
            "credit_now_overdue_money": 0,
            "loan_now_overdue_money": 0,
            "single_credit_or_loan_5year_overdue_max_month": 0,
            "single_credit_overdue_2year_cnt": 0,
            "single_loan_overdue_2year_cnt": 0,
            "credit_overdue_2year": 0,
            "loan_consume_overdue_2year": 0,
            "loan_scured_five_a_level_abnormality_cnt": 0,
            "extension_number": 0,
            "credit_status_bad_cnt_2y": 0,
            "credit_status_legal_cnt": 0,
            "credit_status_b_level_cnt": 0,
            "loan_status_bad_cnt": 0,
            "loan_status_legal_cnt": 0,
            "loan_status_b_level_cnt": 0,
            "uncancelled_credit_organization_number": 0,
            "credit_fiveLevel_abnormal_cnt": 0,

            "loan_credit_query_3month_cnt": 0,
            "used_rate": 0,
            "min_payed": 0,
            "unsettled_busLoan_agency_number": 0,
            "unsettled_consume_agency_cnt": 0,
            "unsettled_small_loan_org_cnt": 0,
            "unsettled_loan_agency_number": 0
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _credit_info(self):
        df = self._basic_df()
        if df.shape[0] > 0:
            if self.base_type == 'U_PERSONAL' or self.base_type == 'U_COM_CT_PERSONAL':
                # 贷款五级分类存在“关注、次级、可疑、损失”
                self.variables['loan_fiveLevel_a_level_cnt'] = get_answer(df, 'JKR_LSJZXXX_FiveLevel')
                self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'JKR_LSJZXXX_NumberOfCreditQuery')
                # total_limit = get_answer(df, 'LSZX_Total_Credit') + get_answer(df, 'LSZX_All_Credit')
                # used_rate = max(get_answer(df, 'LSZX_Used_limit') + get_answer(df, 'LSZX_Overdraft_Balance'),
                #                 get_answer(df, 'LSZX_AllUseQuota') + get_answer(df, 'LSZX_Month_OverdraftBalance')) / \
                #     (total_limit if total_limit > 0 else 1)
                # min_payed = get_answer(df, 'LSZX_MinimumRepayment')
                total_limit = get_answer(df, 'JKR_LSJZXXX_DebitCardAmount') + get_answer(df,
                                                                                         'JKR_LSJZXXX_TotalCreditAmount')
                used_rate = max(
                    get_answer(df, 'JKR_LSJZXXX_DebitCardUsedAmount') + get_answer(df, 'JKR_LSJZXXX_OverDraftAmount'), \
                    get_answer(df, 'JKR_LSJZXXX_NearlySixMonthAmount') + get_answer(df,
                                                                                    'JKR_LSJZXXX_NearlySixMonthODA')) / (
                                total_limit if total_limit > 0 else 1)
                min_payed = get_answer(df, 'JKR_LSJZXXX_LowestCreditCount')
                self.variables['used_rate'] = used_rate
                self.variables['min_payed'] = min_payed
                # self.variables['credit_overdrawn_min_payed_cnt'] = 1 if used_rate >= 0.8 and min_payed >= 2 else 0
                # loan_df = df[
                #     (df['question_no'].isin(['LSZX_Loan_Amount', 'LSZX_Loan_Institutions', 'LSZX_Loan_Nature',
                #                             'LSZX_GuaranteeMode'])) &
                #     (df['answer_content'] != '抵质押')]
                loan_df = df[df['question_no'].isin(['JKR_LSJZXXX_OrgNameOrCode', 'JKR_LSJZXXX_LoanNature'])]
                if loan_df.shape[0] > 0:
                    loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                    # 经营性贷款在贷机构数
                    self.variables['unsettled_busLoan_agency_number'] = loan_df[
                        loan_df['JKR_LSJZXXX_LoanNature'] == '经营贷']['JKR_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_consume_agency_cnt'] = loan_df[
                        loan_df['JKR_LSJZXXX_LoanNature'] == '消费贷']['JKR_LSJZXXX_OrgNameOrCode'].nunique()
                    # self.variables['unsettled_small_loan_org_cnt'] = loan_df[
                    #     loan_df['LSZX_Loan_Institutions'].astype(str).str.contains('小额')
                    # ]['LSZX_Loan_Institutions'].nunique()
                    self.variables['unsettled_loan_agency_number'] = loan_df['JKR_LSJZXXX_OrgNameOrCode'].nunique()
            elif self.base_type == 'U_PER_SP_PERSONAL' or self.base_type == 'U_COM_CT_SP_PERSONAL':
                self.variables['loan_fiveLevel_a_level_cnt'] = get_answer(df, 'PO_LSJZXXX_FiveLevel')
                self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'PO_LSJZXXX_NumberOfCreditQuery')
                # total_limit = get_answer(df, 'LSZX_Card_AllAmount') + get_answer(df, 'LSZX_Permitcard_AllAmount')
                # used_rate = max(get_answer(df, 'LSZX_Card_Used') + get_answer(df, 'LSZX_Permitcard_OverdraftLimit'),
                #                 get_answer(df, 'LSZX_Card_SixMounthUsedAmount') +
                #                 get_answer(df, 'LSZX_Card_SixMounthOverdraftAmount')) / \
                #     (total_limit if total_limit > 0 else 1)
                # min_payed = get_answer(df, 'LSZX_Card_LowestNum')
                total_limit = get_answer(df, 'PO_LSJZXXX_DebitCardAmount') + get_answer(df,
                                                                                        'PO_LSJZXXX_TotalCreditAmount')
                used_rate = max(
                    get_answer(df, 'PO_LSJZXXX_DebitCardUsedAmount') + get_answer(df, 'PO_LSJZXXX_OverDraftAmount'), \
                    get_answer(df, 'PO_LSJZXXX_NearlySixMonthAmount') + get_answer(df,
                                                                                   'PO_LSJZXXX_NearlySixMonthODA')) / (
                                total_limit if total_limit > 0 else 1)
                min_payed = get_answer(df, 'PO_LSJZXXX_LowestCreditCount')
                self.variables['used_rate'] = used_rate
                self.variables['min_payed'] = min_payed
                # self.variables['credit_overdrawn_min_payed_cnt'] = 1 if used_rate >= 0.8 and min_payed >= 2 else 0
                # loan_df = df[
                #     (df['question_no'].isin(['LSZX_LoanAmount', 'LSZX_CreditorsName', 'LSZX_LoanNature',
                #                              'LSZX_GuarantyStyle'])) &
                #     (df['answer_content'] != '抵质押')]
                loan_df = df[df['question_no'].isin(['PO_LSJZXXX_OrgNameOrCode', 'PO_LSJZXXX_LoanNature'])]
                if loan_df.shape[0] > 0:
                    loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                    self.variables['unsettled_busLoan_agency_number'] = loan_df[
                        loan_df['PO_LSJZXXX_LoanNature'] == '经营贷']['PO_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_consume_agency_cnt'] = loan_df[
                        loan_df['PO_LSJZXXX_LoanNature'] == '消费贷']['PO_LSJZXXX_OrgNameOrCode'].nunique()
                    # self.variables['unsettled_small_loan_org_cnt'] = loan_df[
                    #     loan_df['LSZX_LoanNature'].str.contains('小额')]['LSZX_LoanNature'].nunique()
                    self.variables['unsettled_loan_agency_number'] = loan_df['PO_LSJZXXX_OrgNameOrCode'].nunique()

    # 从risk_report_record.out_data获取数据
    def _risk_report_record_df(self):
        sql = '''
            select rrr.out_data from risk_report_record rrr left join cus_basic cb on rrr.report_main_cus_no =cb.cus_no 
            where cb.cert_code =%(cert_code)s and cb.cus_type='PERSONAL' and rrr.product_code='07001' order by rrr.created_date desc
        '''
        df = sql_to_df(sql, params={'cert_code': self.id_card_no})
        return df

    # 从征信解析系统获得指标
    def _risk_credit_info(self):
        df = self._risk_report_record_df()
        out_data = json.loads(df.iloc[0]['out_date'])
        if df.shape[0] > 0:
            self.variables['loan_fiveLevel_a_level_cnt'] = out_data.get('loan_fiveLevel_a_level_cnt')
            self.variables['loan_credit_query_3month_cnt'] = out_data.get('loan_credit_query_3month_cnt')
            self.variables['credit_overdrawn_min_payed_cnt'] = out_data.get('credit_overdrawn_2card')
            self.variables['unsettled_busLoan_agency_number'] = out_data.get('unsettled_busLoan_agency_number')
            self.variables['unsettled_consume_agency_cnt'] = out_data.get('unsettled_consume_agency_cnt')
            self.variables['unsettled_loan_agency_number'] = out_data.get('unsettled_loan_agency_number')

            # 问卷无法获取，但征信解析可以获取的拦截指标
            self.variables['public_sum_count'] = out_data.get('public_sum_count')
            self.variables['credit_now_overdue_money'] = out_data.get('credit_now_overdue_money')
            self.variables['single_credit_overdue_2year_cnt'] = out_data.get('single_credit_overdue_2year_cnt')
            self.variables['credit_overdue_2year'] = out_data.get('credit_overdue_2year')
            self.variables['loan_consume_overdue_2year'] = out_data.get('loan_consume_overdue_2year')
            self.variables['loan_scured_five_a_level_abnormality_cnt'] = out_data.get(
                'loan_scured_five_a_level_abnormality_cnt')
            self.variables['credit_status_legal_cnt'] = out_data.get('credit_status_legal_cnt')
            self.variables['credit_status_b_level_cnt'] = out_data.get('credit_status_b_level_cnt')
            self.variables['loan_status_bad_cnt'] = out_data.get('loan_status_bad_cnt')
            self.variables['loan_status_legal_cnt'] = out_data.get('loan_status_legal_cnt')
            self.variables['loan_status_b_level_cnt'] = out_data.get('loan_status_b_level_cnt')
            self.variables['uncancelled_credit_organization_number'] = out_data.get(
                'uncancelled_credit_organization_number')
            self.variables['extension_number'] = out_data.get('extension_number')

    # 从征信解析获取的负债信息
    def _credit_debt_info(self):
        df = self._risk_report_record_df()
        out_data = json.loads(df.iloc[0]['out_data'])
        undestory_used_limit = out_data.get('total_credit_quota_used')
        undestory_avg_use = out_data.get('total_credit_avg_used_6m')
        undestory_semi_overdraft = out_data.get('total_semi_credit_quota_used')
        undestory_semi_avg_overdraft = out_data.get('total_semi_credit_avg_used_6m')
        total_loan_amount = sum(out_data.get('loan_detail_loan_amount'))
        total_credit_debt_amt = max(undestory_used_limit + undestory_semi_overdraft,
                                    undestory_avg_use + undestory_semi_avg_overdraft) + total_loan_amount
        return total_credit_debt_amt


    def transform(self):
        self._credit_info()
        # self._risk_credit_info()
        # self._credit_debt_info()
