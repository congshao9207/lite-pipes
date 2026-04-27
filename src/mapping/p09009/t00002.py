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
            "unsettled_loan_agency_number": 0,

            "loan_principal_overdue_5y": 0,
            "serious_account_status": 0,
            "settled_five_level_cnt": 0,
            "credit_now_overdue": 0,
            "loan_now_overdue": 0,
            "loan_credit_status_b_level": 0,
            "loan_credit_overdue_2y_cnt": 0,
            "loan_credit_continuous_overdue_2y_cnt": 0
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def _strategy_choice(self):
        dic_df = self._dic_df()
        if dic_df.shape[0] > 0:
            self.variables['template_no'] = dic_df['template_no'][0]
        if 'X_UNIVERSAL' in dic_df['template_no'].to_list():
            self._credit_info()
            self._credit_info_xty()
        else:
            self._credit_info()

    def _credit_info(self):
        df = self._basic_df()
        if df.shape[0] > 0:
            if self.base_type == 'U_PERSONAL' or self.base_type == 'U_COM_CT_PERSONAL':
                # 贷款五级分类存在“关注、次级、可疑、损失”
                self.variables['loan_fiveLevel_a_level_cnt'] = get_answer(df, 'JKR_LSJZXXX_FiveLevel')
                self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'JKR_LSJZXXX_NumberOfCreditQuery')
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
                loan_df = df[df['question_no'].isin(['JKR_LSJZXXX_OrgNameOrCode', 'JKR_LSJZXXX_LoanNature'])]
                if loan_df.shape[0] > 0:
                    loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                    # 经营性贷款在贷机构数
                    self.variables['unsettled_busLoan_agency_number'] = loan_df[
                        loan_df['JKR_LSJZXXX_LoanNature'] == '经营贷']['JKR_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_consume_agency_cnt'] = loan_df[
                        loan_df['JKR_LSJZXXX_LoanNature'] == '消费贷']['JKR_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_loan_agency_number'] = loan_df['JKR_LSJZXXX_OrgNameOrCode'].nunique()
            elif self.base_type == 'U_PER_SP_PERSONAL' or self.base_type == 'U_COM_CT_SP_PERSONAL':
                self.variables['loan_fiveLevel_a_level_cnt'] = get_answer(df, 'PO_LSJZXXX_FiveLevel')
                self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'PO_LSJZXXX_NumberOfCreditQuery')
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
                loan_df = df[df['question_no'].isin(['PO_LSJZXXX_OrgNameOrCode', 'PO_LSJZXXX_LoanNature'])]
                if loan_df.shape[0] > 0:
                    loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                    self.variables['unsettled_busLoan_agency_number'] = loan_df[
                        loan_df['PO_LSJZXXX_LoanNature'] == '经营贷']['PO_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_consume_agency_cnt'] = loan_df[
                        loan_df['PO_LSJZXXX_LoanNature'] == '消费贷']['PO_LSJZXXX_OrgNameOrCode'].nunique()
                    self.variables['unsettled_loan_agency_number'] = loan_df['PO_LSJZXXX_OrgNameOrCode'].nunique()

    def _credit_info_xty(self):
        df = self._basic_df()
        if df.shape[0] > 0:
            if self.base_type == 'U_PERSONAL' or self.base_type == 'U_COM_CT_PERSONAL':
                self.variables['loan_principal_overdue_5y'] = get_answer(df, 'JKR_LSJZXXX_OverduePrincipal')
                serious_account_status = df[df['question_no'] == 'JKR_LSJZXXX_BadDebts']['answer_content'].to_list()[0]
                self.variables['serious_account_status'] = 1 if serious_account_status != '否' else 0
                settled_five_level_cnt = df[df['question_no'] == 'JKR_LSJZXXX_Settled']['answer_content'].to_list()[0]
                self.variables['settled_five_level_cnt'] = 1 if settled_five_level_cnt != '否' else 0
                self.variables['credit_now_overdue'] = get_answer(df, 'JKR_LSJZXXX_DebitCardOverdue')
                self.variables['loan_now_overdue'] = get_answer(df, 'JKR_LSJZXXX_LoanOverdue')
                loan_credit_status_b_level = df[
                    df['question_no'] == 'JKR_LSJZXXX_StopPaymentOrFreeze']['answer_content'].to_list()[0]
                self.variables['loan_credit_status_b_level'] = 1 if loan_credit_status_b_level != '否' else 0
                self.variables['loan_credit_overdue_2y_cnt'] = get_answer(df, 'JKR_LSJZXXX_OverdueTimes')
                self.variables['loan_credit_continuous_overdue_2y_cnt'] = get_answer(
                    df, 'JKR_LSJZXXX_ContinuityOverdueTimes')
            elif self.base_type == 'U_PER_SP_PERSONAL' or self.base_type == 'U_COM_CT_SP_PERSONAL':
                self.variables['loan_principal_overdue_5y'] = get_answer(df, 'PO_QY_LSJZXXX_OverduePrincipal')
                serious_account_status = df[df['question_no'] == 'PO_LSJZXXX_BadDebts']['answer_content'].to_list()[0]
                self.variables['serious_account_status'] = 1 if serious_account_status != '否' else 0
                settled_five_level_cnt = df[df['question_no'] == 'PO_LSJZXXX_Settled']['answer_content'].to_list()[0]
                self.variables['settled_five_level_cnt'] = 1 if settled_five_level_cnt != '否' else 0
                self.variables['credit_now_overdue'] = get_answer(df, 'PO_LSJZXXX_DebitCardOverdue')
                self.variables['loan_now_overdue'] = get_answer(df, 'PO_LSJZXXX_LoanOverdue')
                loan_credit_status_b_level = df[
                    df['question_no'] == 'PO_LSJZXXX_StopPaymentOrFreeze']['answer_content'].to_list()[0]
                self.variables['loan_credit_status_b_level'] = 1 if loan_credit_status_b_level != '否' else 0
                self.variables['loan_credit_overdue_2y_cnt'] = get_answer(df, 'PO_LSJZXXX_OverdueTimes')
                self.variables['loan_credit_continuous_overdue_2y_cnt'] = get_answer(
                    df, 'PO_LSJZXXX_ContinuityOverdueTimes')

    def transform(self):
        self._strategy_choice()
