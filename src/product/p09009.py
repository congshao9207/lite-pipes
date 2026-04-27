import json
import traceback

import requests
from flask import request
from jsonpath import jsonpath

from config import STRATEGY_URL
from exceptions import ServerException
from logger.logger_util import LoggerUtil
from mapping.mapper import translate_for_strategy
from mapping.t00000 import T00000
from mapping.utils.np_encoder import NpEncoder
from product.generate import Generate
from product.p_utils import _build_request, score_to_int, _get_biz_types, _relation_risk_subject
from service.base_type_service_v2 import BaseTypeServiceV2
from util.type_converter import format_var
from view.mapper_detail import STRATEGE_DONE, translate_for_report_detail

logger = LoggerUtil().logger(__name__)


class P09009(Generate):
    def __init__(self) -> None:
        super().__init__()
        self.response: {}

    def shake_hand_process(self):
        try:
            json_data = request.get_json()
            req_no = json_data.get('reqNo')
            product_code = json_data.get('productCode')
            biz_product_code = json_data.get('bizProductCode')
            query_data_array = json_data.get('queryData')
            loan_create_date = json_data.get('loanCreateDate')
            industry = json_data.get("industry")
            base_type_service = BaseTypeServiceV2(query_data_array)
            response_array = []
            for data in query_data_array:
                response_array.append(
                    self._shake_hand_response(base_type_service, data, biz_product_code, req_no, json_data))
            resp = {
                'productCode': product_code,
                'bizProductCode': biz_product_code,
                'loanCreateDate': loan_create_date,
                'reqNo': req_no,
                'industry': industry,
                'queryData': response_array
            }
            self.response = resp
        except Exception as err:
            logger.error(traceback.format_exc())
            raise ServerException(description=str(err))

    def strategy_process(self):
        # 获取请求参数
        try:
            json_data = request.get_json()
            strategy_param = json_data.get('strategyParam')
            req_no = strategy_param.get('reqNo')
            product_code = strategy_param.get('productCode')
            biz_product_code = strategy_param.get('bizProductCode')
            loan_create_date = strategy_param.get('loanCreateDate')
            query_data_array = strategy_param.get('queryData')
            query_data_array,cached_data_many=self._create_message(query_data_array)
            subject = []
            # 遍历query_data_array调用strategy
            index = -1
            count = len(query_data_array)
            #聚合与初步额度biz_types
            preliminary_limit_biz_types = set()
            intercept = False
            # 每个主体循环执行额度模型前置拦截
            for data,cached_data in zip(query_data_array,cached_data_many):
                index = index + 1
                user_type = data.get('userType')
                name = data.get('name')
                relation=data.get('relation')
                logger.info("loop %s index %d//%d begin", req_no, index, count)
                resp, next_biz_types = self._strategy_hand(json_data, data, biz_product_code, req_no,relation,cached_data)
                if len(resp)==0:
                    continue
                logger.info("loop %s index %d//%d end", req_no, index, count)
                subject.append(resp)
                for next_biz in next_biz_types:
                    if next_biz != "fffff":
                        preliminary_limit_biz_types.add(next_biz)
                if user_type != "DIYAWU":
                    risk_result = jsonpath(resp, "$..risk_result")
                    intercept |= risk_result and "D" in risk_result


            # 如果未命中不准入，执行额度模型
            # strategy_resp = None
            # variables = None
            # if not intercept:
            #     variables = self.input_variables_invoke(product_code, json_data, list(biz_types), query_data_array,
            #                                             diya_red_list,loan_create_date)
            #
            #     variables["segment_name"] = "quota_model"
            #     strategy_resp = self.invoke_strategy(variables, product_code, req_no)
            #     logger.info("final invoke_strategy end :%s ", req_no)
            #     score_to_int(strategy_resp)
            # 20231218 正定项目放开限制
            #聚合规则和初步额度
            strategyinputvariables = self.input_variables_invoke(biz_product_code, json_data, preliminary_limit_biz_types, query_data_array,
                                                     loan_create_date)

            strategyinputvariables["segment_name"] = "quota_model"
            strategyinputvariables["term"] = strategy_param['term']
            strategyinputvariables['apply_amo'] = query_data_array[0]['applyAmo']
            strategyresult = self.invoke_strategy(strategyinputvariables, biz_product_code, req_no)
            logger.info("preliminary limit invoke_strategy end :%s ", req_no)
            guarantor_increase_factor_biz_types, categories = _get_biz_types(strategyresult)

            #小通用无提额系数
            if strategyinputvariables["template_no"]!='X_UNIVERSAL':
                ff=0
                credit_dict={}
                #主担保人提额系数
                for data,cached_data in zip(query_data_array,cached_data_many):
                    user_name = data.get('name')
                    id_card_no = data.get('idno')
                    phone = data.get('phone')
                    user_type = data.get('userType')
                    base_type = data.get('baseType')
                    data['loan_create_date'] = loan_create_date
                    if data.get('surveyType')=="T0" or data.get('surveyType')== None:
                        continue

                    variables, _ = translate_for_strategy(biz_product_code, guarantor_increase_factor_biz_types, user_name, id_card_no, phone,
                                                          user_type, base_type, self.df_client, data,cached_data,
                                                          full_msg=json_data)
                    if variables['is_primary_guarantor']==0:
                        continue
                    variables["segment_name"] = "guarantor_coefficient"
                    variables["E"]=jsonpath(strategyresult, '$..E')[0]
                    strategy_resp = self.invoke_strategy(variables, biz_product_code, req_no)
                    logger.info("guarantor increase factor invoke_strategy end :%s ", req_no)
                    credit_dict[data.get('surveyType')]=jsonpath(strategy_resp, '$..Variables')[0]
                    ff+=jsonpath(strategy_resp, '$..ff')[0]

                fs=min([ff,0.5])

                strategyinputvariables['fs']=fs
                strategyinputvariables['E'] = jsonpath(strategyresult, '$..E')[0]
                strategyinputvariables["segment_name"] = "final_limit_and_pricing_model"
                strategyinputvariables["ins_no"] = strategy_param['instNo']
                # strategyinputvariables['guarantee_types'] = json_data['guaranteeTypes']
                strategyinputvariables['guarantee_types'] = strategy_param['guaranteeTypes']
                strategy_resp = self.invoke_strategy(strategyinputvariables, biz_product_code, req_no)
                logger.info("final invoke_strategy end :%s ", req_no)
                score_to_int(strategy_resp)
                strategyresult['StrategyOneResponse']['Body']['Application']['Variables'].update(jsonpath(strategy_resp, '$..Variables')[0])
                strategyresult['StrategyOneResponse']['Body']['Application']['Variables'].update(credit_dict)


            # 封装最终返回json
            resp_end = self._create_strategy_resp(strategyresult, strategyinputvariables, None, subject, json_data)
            format_var(None, None, -1, resp_end)
            logger.info("response:%s", json.dumps(resp_end, cls=NpEncoder))
            self.response = resp_end
        except Exception as err:
            logger.error(traceback.format_exc())
            raise ServerException(description=str(err))

    def input_variables_invoke(self, biz_product_code, json_data, biz_types, query_data_array,
                               loan_create_date):
        for data in query_data_array:
            if data["relation"] == "MAIN":
                user_name = data.get('name')
                id_card_no = data.get('idno')
                phone = data.get('phone')
                user_type = data.get('userType')
                base_type = data.get('baseType')
                data['loan_create_date'] = loan_create_date

                variables, _ = translate_for_strategy(biz_product_code, biz_types, user_name, id_card_no, phone,
                                                      user_type, base_type, self.df_client, data,
                                                      full_msg=json_data)
                return variables
        return None

    @staticmethod
    def _create_strategy_resp(strategy_resp, variables, common_detail, subject, json_data):
        resp = {
            'strategyInputVariables': variables,
            'strategyResult': strategy_resp,
            'commonDetail': common_detail,
            'subject': subject
        }
        return resp

    def _strategy_hand(self, json_data, data, biz_product_code, req_no,relation,cached_data):
        user_name = data.get('name')
        id_card_no = data.get('idno')
        phone = data.get('phone')
        user_type = data.get('userType')
        codes = data.get('bizType')
        base_type = data.get('baseType')
        biz_types = codes.copy()
        # biz_types.append('00000')

        variables, out_decision_code = translate_for_strategy(biz_product_code, biz_types, user_name, id_card_no, phone,
                                                              user_type, base_type, self.df_client, data,cached_data,
                                                              full_msg=json_data)
        variables['apply_amo']=data['applyAmo']
        variables['user_type'] = user_type
        origin_input = {'out_strategyBranch': ','.join(filter(lambda e: e != "00000", codes))}
        # 合并新的转换变量
        origin_input.update(variables)
        origin_input["segment_name"] = "rules_intercept"
        if relation=='MAIN':
            diff_type='MAIN'
        elif relation=='GUARANTOR':
            diff_type='GUARANTOR'
            is_primary_guarantor=variables['is_primary_guarantor']
            guarantor_type=variables['guarantor_type']
            if is_primary_guarantor==0 and guarantor_type!='3':
                return {}, []
            origin_input['is_primary_guarantor'] = is_primary_guarantor
            origin_input['guarantor_type'] = guarantor_type

        else:
            return {}, []

        origin_input['user_type'] = user_type
        origin_input["diff_type"]=diff_type

        strategy_resp = self.invoke_strategy(origin_input, biz_product_code, req_no)
        logger.info("strategy_resp:%s", json.dumps(strategy_resp))
        score_to_int(strategy_resp)
        biz_types, categories = _get_biz_types(strategy_resp)

        resp = {}
        self._calc_view_variables(base_type, biz_types, json_data, data, id_card_no, out_decision_code, phone,
                                  biz_product_code, resp, strategy_resp, user_name, user_type, variables)
        return resp, biz_types

    @staticmethod
    def invoke_strategy(variables, biz_product_code, req_no):
        strategy_request = _build_request(req_no, biz_product_code, variables)
        logger.info("strategy_request:%s", strategy_request)
        strategy_response = requests.post(STRATEGY_URL, json=strategy_request)
        logger.debug("strategy_response%s", strategy_response)
        if strategy_response.status_code != 200:
            raise Exception("strategyOne错误:" + strategy_response.text)
        strategy_resp = strategy_response.json()
        error = jsonpath(strategy_resp, '$..Error')
        if error:
            raise Exception("决策引擎返回的错误：" + ';'.join(jsonpath(strategy_resp, '$..Description')))
        return strategy_resp

    @staticmethod
    def _calc_view_variables(base_type, biz_types, json_data, data, id_card_no, out_decision_code, phone, biz_product_code,
                             resp, strategy_resp, user_name, user_type, variables):
        """
        每次循环后封装每个主体的resp信息
        """
        data['strategyInputVariables'] = variables
        if STRATEGE_DONE in biz_types:
            detail = translate_for_report_detail(biz_product_code, user_name, id_card_no, phone,
                                                 user_type, base_type, json_data)
            resp['reportDetail'] = detail
        # 处理关联人
        _relation_risk_subject(strategy_resp, out_decision_code)
        resp['strategyResult'] = strategy_resp
        resp['queryData'] = data

    def _shake_hand_response(self, base_type_service, data, biz_product_code, req_no, full_msg):
        """
        和决策交互，封装response
        :param data:
        :param product_code:
        :param req_no:
        :return:
        """
        user_type = data.get('userType')
        # 获取base_type
        if user_type == "DIYAWU":
            base_type = "OTHERS"
        else:
            base_type = base_type_service.parse_base_type(data)
        varies = {"biz_product_code": biz_product_code, "segment_name": "HAND_SHAKE", 'out_strategyBranch': '00000',
                  'user_type': user_type,"survey_type":data.get('surveyType')}
        # 决策要求一直要加上00000，用户基础信息。

        resp_json = self.invoke_strategy(varies, biz_product_code, req_no)
        biz_types, categories = _get_biz_types(resp_json)

        resp = {}
        resp.update(data)
        resp['baseType'] = base_type
        resp['bizType'] = biz_types
        resp['categories'] = categories

        return resp

    def _create_message(self,query_data_array):
        #问卷数量
        l_surveyType=[]
        #问卷相应报文
        l_message=[]
        #关联关系报文
        l_relation_message=[]
        for data in query_data_array:
            surveyType=data.get('surveyType')
            guarantorRelEnum=data.get('guarantorRelEnum')
            relation=data['relation']
            if relation=='MAIN':
                l_message.append(data)
                if surveyType not in l_surveyType:
                    if surveyType == None:
                        surveyType = "T0"
                    l_surveyType.append(surveyType)
            elif guarantorRelEnum=='G0':
                if surveyType not in l_surveyType:
                    l_surveyType.append(surveyType)
                l_message.append(data)
            else:
                pass

        for i in l_surveyType:
            l = []
            for data in query_data_array:
                if i=='T0' and (data.get('surveyType')==None or data.get('surveyType')=='T0'):
                    l.append(data)
                elif data.get('surveyType') == i:
                    l.append(data)
            l_relation_message.append(l)

        for i in range(len(l_surveyType)):
            message = l_message[i]
            surveytype = l_surveyType[i]
            for data in query_data_array:
                if data.get('surveyType')==surveytype:
                    if message['userType']=='PERSONAL':
                        if data['relation'] == 'SPOUSE':
                            message['spouse_name'] = data['name']
                            message['spouse_id'] = data['idno']
                            break
                        if data.get('guarantorRelEnum')=='G1':
                            message['spouse_name']=data['name']
                            message['spouse_id'] = data['idno']
                            break

                    if surveytype=='T0' and message['userType']=='COMPANY' and data.get('guarantorRelEnum')=='M3':
                        message['controller_name']=data['name']
                        for data_t0 in query_data_array:
                            if surveytype=='T0' and data_t0.get('guarantorRelEnum')=='M4':
                                message['controller_spouse_name'] = data_t0['name']

                    if surveytype=='T0' and message['userType']=='COMPANY' and data.get('guarantorRelEnum')=='M5':
                        message['legal_name']=data['name']
                        for data_t0 in query_data_array:
                            if surveytype=='T0' and data_t0.get('guarantorRelEnum')=='M6':
                                message['legal_spouse_name'] = data_t0['name']


        return l_message,l_relation_message


