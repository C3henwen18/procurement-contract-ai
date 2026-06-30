"""
AI 审查服务 - 支持任意 OpenAI 兼容接口（DeepSeek、OpenAI 等）
"""
import json
import time
from config import Config
_LABEL_MAP = {
    "project_name": "项目名称",
    "supplier": "供应商",
    "estimate_amount": "估算金额",
    "budget_amount": "预算金额",
    "contract_price": "合同价",
    "department": "申请部门",
    "procurement_method": "采购方式",
    "contract_type": "合同类型",
    "supplier_source": "供应商来源",
    "reviewer": "审查人",
    "amount": "金额",
    "contract_title": "合同名称",
}


def _format_basic_info(basic_info):
    """将 basic_info 的 key 映射为中文标签后格式化输出"""
    if not basic_info:
        return ""
    lines = []
    for k, v in basic_info.items():
        if v:
            label = _LABEL_MAP.get(k, k)
            lines.append(f"  {label}：{v}")
    if lines:
        return "\n".join(lines)
    return ""



def _build_procurement_prompt(contract_text, basic_info):
    """采购合规审查 - 审查采购流程的合规性（适用于采购文件）"""
    sections = """
审查项目分为以下四大模块：

一、基础信息（4项）
二、采购程序合规审查（7项）
三、供应商合规审查（7项）
四、采购价格与成交管理（5项）

每项审查需输出：
1. 是否符合（是/否/不适用/待确认）
2. 问题描述（如发现风险，详细说明）
3. 处理意见（建议的整改措施）

风险等级保持原清单设定。
"""

    info_text = ""
    if basic_info:
        fmt = _format_basic_info(basic_info)
        if fmt:
            info_text = "项目基本信息：\n" + fmt

    prompt = (
        "你是一名专业的采购合规审查专家。请根据以下采购文件内容和项目信息，逐项完成采购合规审查。注意：采购文件中包含的合同模板仅为格式参考，并非已签署的正式合同，因此不对合同条款本身做实质审查。审查时需参照江苏交控数字交通研究院有限公司的采购管理规定、小额采购管理细则等制度文件进行判断。\n\n供应商来源合规要求：供应商来源分为公告邀请和直接邀请两种。采用招标、询比采购、竞价采购方式的，不宜选用直接邀请，应采用公告邀请。采用比选采购、谈判采购方式的，两者皆可。直接采购通常采用直接邀请。\n\n"
        + info_text
        + "\n\n采购文件内容：\n---\n"
        + contract_text[:8000]
        + "\n---\n"
        + sections
        + "\n\n请严格按照以下 JSON 格式输出审查结果（不要输出 markdown 代码块，直接输出 JSON）：\n"
        + '{\n'
        + '  "summary": {\n'
        + '    "total_items": 23,\n'
        + '    "compliant": 0,\n'
        + '    "non_compliant": 0,\n'
        + '    "pending": 0,\n'
        + '    "na": 0,\n'
        + '    "risk_high": 0,\n'
        + '    "risk_medium": 0,\n'
        + '    "risk_low": 0\n'
        + '  },\n'
        + '  "sections": [{\n'
        + '    "name": "采购程序合规审查",\n'
        + '    "items": [{\n'
        + '      "id": "item_1",\n'
        + '      "seq": 1,\n'
        + '      "title": "采购方式合规性",\n'
        + '      "standard": "采购方式选择是否合规",\n'
        + '      "risk_level": "中",\n'
        + '      "is_compliant": "是",\n'
        + '      "issue": "","suggestion": ""\n'
        + '    }]\n'
        + '  }],\n'
        + '  "overall_risk": "低",\n'
        + '  "key_findings": ["主要发现1", "主要发现2"],\n'
        + '  "recommendations": ["建议1", "建议2"]\n'
        + '}\n\n'
        + "注意：\n"
        + "- 风险等级：高/中/低\n"
        + '- is_compliant 取值：是/否/不适用/待确认\n'
        + '- 采购文件中的合同模板仅作格式参考，不对合同条款实质内容进行审查\n'
        + '- 如果信息不足以判断某项，请标注"待确认"并在问题描述中说明缺少什么信息\n'
        + "- 对于高风险项，请务必给出具体的处理意见\n"
    )
    return prompt


def _build_contract_prompt(contract_text, basic_info, procurement_context=None):
    """正式合同审查 - 审查已签署合同的条款完备性与合规性（适用于正式合同）"""
        # 如果有关联的采购审查结果，在前面追加上下文
    procurement_note = ""
    if procurement_context:
        project = procurement_context.get('project_name', '相关采购项目')
        findings = procurement_context.get('key_findings', [])
        recs = procurement_context.get('recommendations', [])
        risk = procurement_context.get('overall_risk', '未知')
        procurement_note = f"""【关联采购审查结果】
本项目之前已完成采购合规审查（项目：{project}，综合风险：{risk}），
审查发现以下问题：
"""
        for f in findings:
            procurement_note += f"- {f}\n"
        if recs:
            procurement_note += "\n提出的整改建议：\n"
            for r in recs:
                procurement_note += f"- {r}\n"
        procurement_note += "\n请结合上述采购审查中发现的问题，对正式合同条款进行审查，确保正式合同已针对这些问题进行完善。\n\n"

    sections = """
审查项目分为以下四大模块：

一、合同主体与签署审查（5项）
二、合同条款完备性审查（7项）
三、合同金额与付款条款审查（5项）
四、交付、验收与质量审查（5项）

每项审查需输出：
1. 是否符合（是/否/不适用/待确认）
2. 问题描述（如发现风险，详细说明）
3. 处理意见（建议的整改措施）

风险等级保持原清单设定。
"""

    info_text = ""
    if basic_info:
        fmt = _format_basic_info(basic_info)
        if fmt:
            info_text = "合同基本信息：\n" + fmt

    prompt = (
        "你是一名专业的合同审查专家。请根据以下正式合同文本和项目信息，逐项完成合同合规审查。注意：这是已签署或待签署的正式合同，需对合同条款的合法性、完备性和风险进行全面审查。审查时需参照江苏交控数字交通研究院有限公司的合同管理办法等制度文件进行判断。\n\n注意：合同文本各组成部分存在解释顺序，如果不同文件条款出现冲突，按以下顺序优先解释（排在前面的优先于后面的）：\n1. 合同协议书\n2. 中标通知书\n3. 投标函及其附录\n4. 专用合同条款\n5. 通用合同条款\n\n在审查时应妥善处理条款冲突问题。\n\n"
        + info_text
        + procurement_note
        + "\n\n合同文本内容：\n---\n"
        + contract_text[:8000]
        + "\n---\n"
        + sections
        + "\n\n请严格按照以下 JSON 格式输出审查结果（不要输出 markdown 代码块，直接输出 JSON）：\n"
        + '{\n'
        + '  "summary": {\n'
        + '    "total_items": 22,\n'
        + '    "compliant": 0,\n'
        + '    "non_compliant": 0,\n'
        + '    "pending": 0,\n'
        + '    "na": 0,\n'
        + '    "risk_high": 0,\n'
        + '    "risk_medium": 0,\n'
        + '    "risk_low": 0\n'
        + '  },\n'
        + '  "sections": [{\n'
        + '    "name": "合同主体与签署审查",\n'
        + '    "items": [{\n'
        + '      "id": "item_1",\n'
        + '      "seq": 1,\n'
        + '      "title": "合同主体是否明确",\n'
        + '      "standard": "采购人、成交供应商名称应准确无误",\n'
        + '      "risk_level": "低",\n'
        + '      "is_compliant": "是",\n'
        + '      "issue": "","suggestion": ""\n'
        + '    }]\n'
        + '  }],\n'
        + '  "overall_risk": "低",\n'
        + '  "key_findings": ["主要发现1", "主要发现2"],\n'
        + '  "recommendations": ["建议1", "建议2"]\n'
        + '}\n\n'
        + "注意：\n"
        + "- 风险等级：高/中/低\n"
        + '- is_compliant 取值：是/否/不适用/待确认\n'
        + '- 如果合同信息不足以判断某项，请标注"待确认"并在问题描述中说明缺少什么信息\n'
        + "- 对于高风险项，请务必给出具体的处理意见\n"
    )
    return prompt


def _parse_ai_response(response_text):
    text = response_text.strip()
    if text.startswith("```"):
        text = text.split("```")[1] if "```" in text[3:] else text[3:]
        if text.startswith("json"):
            text = text[4:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()
    return json.loads(text)


def _build_contract_analysis_prompt(contract_text):
    prompt = (
        "你是一名合同审查专家。请从以下合同中提取关键信息，以 JSON 格式输出。\n\n"
        + "合同文本：\n---\n"
        + contract_text[:6000]
        + "\n---\n\n"
        + "输出格式（直接输出 JSON）：\n"
        + '{\n'
        + '  "contract_title": "合同名称",\n'
        + '  "parties": {\n'
        + '    "party_a": "甲方名称",\n'
        + '    "party_b": "乙方名称"\n'
        + '  },\n'
        + '  "contract_amount": "合同金额",\n'
        + '  "payment_terms": "付款条款摘要",\n'
        + '  "delivery_terms": "交付条款摘要",\n'
        + '  "contract_type": "合同类型",\n'
        + '  "signing_date": "签署日期",\n'
        + '  "signing_date": "签署日期",\n'
        + '  "validity_period": "有效期",\n'
        + '  "key_clauses": ["关键条款1", "关键条款2"]\n'
        + '}\n'
    )
    return prompt


def analyze_contract(contract_text, basic_info=None, review_type="procurement", linked_findings=None):
    """
    执行 AI 审查
    review_type: "procurement" 采购审查 / "contract" 合同审查
    """
    if not Config.AI_API_KEY or Config.AI_API_KEY == "这里填你的API密钥":
        return _get_mock_result(basic_info)

    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=Config.AI_API_KEY,
            base_url=Config.AI_API_BASE,
        )

        # 根据审查类型选择提示词
        if review_type == "contract":
            prompt_builder = _build_contract_prompt
            prompt_type = "合同审查"
        else:
            prompt_builder = _build_procurement_prompt
            prompt_type = "采购审查"

        # 如果是合同审查且有关联采购审查，传递上下文
        extra_ctx = linked_findings if review_type == "contract" else None

        # 提取基本信息（仅用于采购审查中的基础信息提取）
        extract_prompt = _build_contract_analysis_prompt(contract_text[:3000])
        extract_response = client.chat.completions.create(
            model=Config.AI_MODEL,
            messages=[{"role": "user", "content": extract_prompt}],
            temperature=0.1,
            max_tokens=2000
        )
        contract_info = _parse_ai_response(extract_response.choices[0].message.content)

        time.sleep(0.5)

        merged_info = {}
        if basic_info:
            merged_info.update(basic_info)
        if contract_info:
            merged_info.update(contract_info)

        if review_type == "contract":
            checklist_prompt = _build_contract_prompt(contract_text, merged_info, extra_ctx)
        else:
            checklist_prompt = _build_procurement_prompt(contract_text, merged_info)
        checklist_response = client.chat.completions.create(
            model=Config.AI_MODEL,
            messages=[{"role": "user", "content": checklist_prompt}],
            temperature=0.1,
            max_tokens=8192
        )
        checklist_result = _parse_ai_response(checklist_response.choices[0].message.content)

        return {
            "contract_info": contract_info,
            "checklist": checklist_result,
            "review_type": review_type,
            "ai_model": Config.AI_MODEL
        }

    except Exception as e:
        return {
            "error": str(e),
            "message": "AI 审查失败，请检查 API 配置。当前已切换到演示模式。",
            "contract_info": {},
            "checklist": _get_mock_result(basic_info),
            "review_type": review_type
        }


def _get_mock_result(basic_info=None):
    return {
    "summary": {
        "total_items": 20,
        "compliant": 10,
        "non_compliant": 2,
        "pending": 7,
        "na": 1,
        "risk_high": 20,
        "risk_medium": 0,
        "risk_low": 0
    },
    "overall_risk": "高",
    "key_findings": [
        "存在部分采购项目未履行完整立项审批流程的情况",
        "小额采购（20万以下）存在拆分金额规避监管的风险",
        "部分合同条款不完整，缺少知识产权、保密等必备条款",
        "供应商履约评价机制尚未有效执行",
        "采购档案完整性有待加强，部分项目资料缺失"
    ],
    "recommendations": [
        "严格执行立项审批制度，杜绝先采后批、无预算采购",
        "加强小额采购监管，完善比价和审批流程",
        "完善合同模板，确保必备条款完整覆盖",
        "建立供应商履约评价体系，评价结果纳入分级管理",
        "建立采购档案定期收集归档机制，确保档案完整可追溯"
    ],
    "sections": [
        {
            "name": "采购立项与需求管理",
            "items": [
                {
                    "id": "item_1",
                    "seq": 1,
                    "title": "项目立项审批合规性",
                    "standard": "①核查采购项目是否履行完整的立项申请与审批流程，审批层级是否符合公司内控权限；②立项申请材料是否完整（需求说明、测算依据、预算来源）；③依据公司《采购管理规定》第二章，采委会负责审议20万元及以上项目的采购实施方案",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_2",
                    "seq": 2,
                    "title": "采购需求合理性与必要性",
                    "standard": "①核查采购品类、配置、规格是否贴合使用场景，有无超标配置、过度功能；②采购数量是否结合项目规模、使用周期合理测算；③依据公司制度，采购需求应经需求部门充分论证",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_3",
                    "seq": 3,
                    "title": "采购预算合规性",
                    "standard": "①核查采购事项是否纳入预算，无预算/超预算且未履行追加程序的不得通过；②预算测算是否完整（单价、总价、税费、运维等）；③依据公司制度，20万以上项目须采委会审议实施方案",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        },
        {
            "name": "采购执行与过程管理",
            "items": [
                {
                    "id": "item_4",
                    "seq": 4,
                    "title": "采购方式合规性",
                    "standard": "①依据公司《采购管理规定》第五章，采购方式包括招标、询比、谈判、竞价、比选、直接采购；②询比采购需3家及以上供应商，谈判采购需2家及以上；③不得化整为零拆分项目金额规避公开招标",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_5",
                    "seq": 5,
                    "title": "供应商资格与准入合规性",
                    "standard": "①供应商资格条件是否与采购需求匹配，有无设置倾向性、排他性门槛；②是否完成供应商资质审查（营业执照、资质证书、信用记录）；③依据公司制度，供应商资格条件应保证竞争有效性",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_6",
                    "seq": 6,
                    "title": "采购流程规范性",
                    "standard": "①核查采购全流程时效是否合规，有无先采购后补流程；②评审过程是否合规，评审办法是否匹配采购需求；③询比采购评审小组5人及以上单数，谈判/比选评审小组3人及以上单数",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_7",
                    "seq": 7,
                    "title": "小额采购（20万以下）合规性",
                    "standard": "①依据公司《小额采购管理细则》，20万元以下小额采购需履行内控审批流程；②需完成市场比价，供应商选取依据充分；③预算2万元以下可参照简化程序；④不得拆分金额规避监管",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        },
        {
            "name": "采购价格与成交管理",
            "items": [
                {
                    "id": "item_8",
                    "seq": 8,
                    "title": "采购价格合理性",
                    "standard": "①报价是否与市场行情、历史采购价匹配，有无虚高情形；②采购限价/评审基准价设定是否合理；③依据公司制度，采购人应进行采购价格测算分析，综合确定可接受的采购价格",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_9",
                    "seq": 9,
                    "title": "成交结果合规性",
                    "standard": "①成交结果是否与评审结果一致，有无擅自更改成交供应商、成交价格的情形；②成交结果公示是否符合规定（公示期不少于3日）；③成交价格是否在预算范围内",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        },
        {
            "name": "合同全流程管理",
            "items": [
                {
                    "id": "item_10",
                    "seq": 10,
                    "title": "合同签订审批与决策程序",
                    "standard": "①涉及'三重一大'事项的合同，是否履行前置决策程序；②无先履行合同后补签的情形；③合同签订前是否完成采购程序",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_11",
                    "seq": 11,
                    "title": "合同条款完备性与合规性",
                    "standard": "①合同条款是否完整（标的、数量、质量、价款、履行期限、验收标准、违约责任、知识产权、保密、争议解决等必备条款）；②合同条款是否与采购文件、中标通知一致",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_12",
                    "seq": 12,
                    "title": "合同会审与审批合规性",
                    "standard": "①合同是否履行完整的会审审批流程，审批单完整可追溯；②是否经法务/合规部门审核；③依据公司制度，合同审批流程按公司合同管理办法执行",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_13",
                    "seq": 13,
                    "title": "合同付款合规性",
                    "standard": "①无超进度、超合同约定、超预算支付的情形；②付款审批单、发票、验收单等支撑资料完整匹配；③预付款、进度款、质保金比例与合同约定一致",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_14",
                    "seq": 14,
                    "title": "合同履约、变更与解除合规性",
                    "standard": "①是否建立合同履约跟踪机制，履约进度、质量与合同约定一致；②合同变更、解除是否履行完整审批流程；③变更无背离原合同实质性内容的情形",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_15",
                    "seq": 15,
                    "title": "合同台账与档案管理",
                    "standard": "①是否建立完整合同管理台账（含主体、标的、金额、期限、付款进度、验收状态）；②合同档案是否定期收集整理、归档及时",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        },
        {
            "name": "履约与验收管理",
            "items": [
                {
                    "id": "item_16",
                    "seq": 16,
                    "title": "验收流程与标准合规性",
                    "standard": "①是否按合同约定的验收标准、验收节点组织验收；②验收组成员是否具备专业能力，验收意见是否明确；③依据公司制度，采购人应对照采购需求逐项验收形成验收报告",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_17",
                    "seq": 17,
                    "title": "供应商履约评价管理",
                    "standard": "①依据公司《承包商（供应商）履约评价实施细则》，是否完成供应商履约评价；②评价内容包含质量、时效、服务、售后等维度；③评价结果是否纳入供应商分级管理",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_18",
                    "seq": 18,
                    "title": "采购交付与入库管理",
                    "standard": "①采购物资/设备是否完成入库登记，账实相符；②入库单、验收单、发票是否匹配；③采购服务交付成果是否完整，符合合同约定",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        },
        {
            "name": "采购档案与归档管理",
            "items": [
                {
                    "id": "item_19",
                    "seq": 19,
                    "title": "采购全流程档案归档",
                    "standard": "①采购项目档案是否完整（立项申请、采购文件、投标文件、评标记录、中标通知、合同、验收单、发票、付款凭证）；②档案是否按规定时限归档；③依据公司制度，采购资料应及时归档备查",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                },
                {
                    "id": "item_20",
                    "seq": 20,
                    "title": "档案保管与使用合规性",
                    "standard": "①是否建立采购档案台账，档案编号、分类、检索规范；②电子档案是否备份；③涉密档案管理是否符合规定",
                    "risk_level": "高",
                    "is_compliant": "待确认",
                    "issue": "",
                    "suggestion": ""
                }
            ]
        }
    ]
}
