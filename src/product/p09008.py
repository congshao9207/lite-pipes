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


class P09008(Generate):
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
                'productCode':product_code,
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
            biz_product_code = strategy_param.get('bizProductCode')
            loan_create_date = strategy_param.get('loanCreateDate')
            query_data_array = strategy_param.get('queryData')
            subject = []
            # 遍历query_data_array调用strategy
            index = -1
            count = len(query_data_array)
            #聚合与初步额度biz_types
            preliminary_limit_biz_types = set()
            intercept = False
            diya_red_list = []
            # 每个主体循环执行额度模型前置拦截
            for data in query_data_array:
                if data["relation"] == "MAIN":
                    index = index + 1
                    user_type = data.get('userType')
                    name = data.get('name')
                    relation=data.get('relation')
                    logger.info("loop %s index %d//%d begin", req_no, index, count)
                    resp, next_biz_types = self._strategy_hand(json_data, data, biz_product_code, req_no,relation)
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
                    # 判断抵押物是否命中问卷规则
                    if user_type == "DIYAWU":
                        risk_result = jsonpath(resp, "$..risk_result")
                        if risk_result and "D" in risk_result:
                            continue
                        else:
                            diya_red_list.append(name)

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
                                                    diya_red_list, loan_create_date)
            strategyinputvariables["term"] = strategy_param['term']
            strategyinputvariables['apply_amo'] = query_data_array[0]['applyAmo']
            strategyinputvariables["segment_name"] = "quota_model"
            strategyresult = self.invoke_strategy(strategyinputvariables, biz_product_code, req_no)
            logger.info("preliminary limit invoke_strategy end :%s ", req_no)

            # 封装最终返回json
            resp_end = self._create_strategy_resp(strategyresult, strategyinputvariables, None, subject, json_data)
            format_var(None, None, -1, resp_end)
            logger.info("response:%s", json.dumps(resp_end, cls=NpEncoder))
            self.response = resp_end
        except Exception as err:
            logger.error(traceback.format_exc())
            raise ServerException(description=str(err))

    def input_variables_invoke(self, biz_product_code, json_data, biz_types, query_data_array, diya_red_list,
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

    def _strategy_hand(self, json_data, data, biz_product_code, req_no,relation):
        user_name = data.get('name')
        id_card_no = data.get('idno')
        phone = data.get('phone')
        user_type = data.get('userType')
        codes = data.get('bizType')
        base_type = data.get('baseType')
        biz_types = codes.copy()
        # biz_types.append('00000')

        variables, out_decision_code = translate_for_strategy(biz_product_code, biz_types, user_name, id_card_no, phone,
                                                              user_type, base_type, self.df_client, data,
                                                              full_msg=json_data)
        variables['apply_amo']=data['applyAmo']
        variables['user_type'] = user_type
        origin_input = {'out_strategyBranch': ','.join(filter(lambda e: e != "00000", codes))}
        # 合并新的转换变量
        origin_input.update(variables)
        origin_input["segment_name"] = "rules_intercept"
        origin_input['user_type'] = user_type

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
                  'user_type': user_type}
        # 决策要求一直要加上00000，用户基础信息。

        resp_json = self.invoke_strategy(varies, biz_product_code, req_no)
        biz_types, categories = _get_biz_types(resp_json)

        resp = {}
        resp.update(data)
        resp['baseType'] = base_type
        resp['bizType'] = biz_types
        resp['categories'] = categories

        return resp



