"""法律知识库种子数据 —— 中国合同审查常用法条。

组织方式：按来源法律和合同类型分组，可直接写入 Milvus。
条文的完整性已尽力核对，但非官方权威版本，生产环境需审计。

覆盖法律：
- 民法典合同编（第一分编 通则 + 第二分编 典型合同）
- 民法典总则编（法律行为、代理、时效）
- 劳动合同法
- 最高人民法院担保制度解释
- 最高人民法院买卖合同解释
"""

from __future__ import annotations

from .models import KnowledgeEntry

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 总则编 — 法律行为/代理/时效（合同效力基础）
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_GENERAL_PRINCIPLES: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC143", text="具备下列条件的民事法律行为有效：（一）行为人具有相应的民事行为能力；（二）意思表示真实；（三）不违反法律、行政法规的强制性规定，不违背公序良俗。",
        source="民法典", article_no="第143条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC146", text="行为人与相对人以虚假的意思表示实施的民事法律行为无效。以虚假的意思表示隐藏的民事法律行为的效力，依照有关法律规定处理。",
        source="民法典", article_no="第146条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC147", text="基于重大误解实施的民事法律行为，行为人有权请求人民法院或者仲裁机构予以撤销。",
        source="民法典", article_no="第147条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC148", text="一方以欺诈手段，使对方在违背真实意思的情况下实施的民事法律行为，受欺诈方有权请求人民法院或者仲裁机构予以撤销。",
        source="民法典", article_no="第148条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC150", text="一方或者第三人以胁迫手段，使对方在违背真实意思的情况下实施的民事法律行为，受胁迫方有权请求人民法院或者仲裁机构予以撤销。",
        source="民法典", article_no="第150条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC151", text="一方利用对方处于危困状态、缺乏判断能力等情形，致使民事法律行为成立时显失公平的，受损害方有权请求人民法院或者仲裁机构予以撤销。",
        source="民法典", article_no="第151条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC153", text="违反法律、行政法规的强制性规定的民事法律行为无效。但是，该强制性规定不导致该民事法律行为无效的除外。违背公序良俗的民事法律行为无效。",
        source="民法典", article_no="第153条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC154", text="行为人与相对人恶意串通，损害他人合法权益的民事法律行为无效。",
        source="民法典", article_no="第154条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC163", text="代理包括委托代理和法定代理。委托代理人按照被代理人的委托行使代理权。法定代理人依照法律的规定行使代理权。",
        source="民法典", article_no="第163条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC171", text="行为人没有代理权、超越代理权或者代理权终止后，仍然实施代理行为，未经被代理人追认的，对被代理人不发生效力。相对人可以催告被代理人自收到通知之日起三十日内予以追认。被代理人未作表示的，视为拒绝追认。",
        source="民法典", article_no="第171条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC172", text="行为人没有代理权、超越代理权或者代理权终止后，仍然实施代理行为，相对人有理由相信行为人有代理权的，代理行为有效。",
        source="民法典", article_no="第172条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC188", text="向人民法院请求保护民事权利的诉讼时效期间为三年。法律另有规定的，依照其规定。诉讼时效期间自权利人知道或者应当知道权利受到损害以及义务人之日起计算。法律另有规定的，依照其规定。但是，自权利受到损害之日起超过二十年的，人民法院不予保护。",
        source="民法典", article_no="第188条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 第一分编 通则
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_GENERAL: list[KnowledgeEntry] = [
    # ── 一般规定 ──
    KnowledgeEntry(
        id="CC463", text="本编调整因合同产生的民事关系。",
        source="民法典", article_no="第463条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC464", text="合同是民事主体之间设立、变更、终止民事法律关系的协议。婚姻、收养、监护等有关身份关系的协议，适用有关该身份关系的法律规定；没有规定的，可以根据其性质参照适用本编规定。",
        source="民法典", article_no="第464条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC465", text="依法成立的合同，受法律保护。依法成立的合同，仅对当事人具有法律约束力，但是法律另有规定的除外。",
        source="民法典", article_no="第465条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC466", text="当事人对合同条款的理解有争议的，应当依据本法第一百四十二条第一款的规定，确定争议条款的含义。合同文本采用两种以上文字订立并约定具有同等效力的，对各文本使用的词句推定具有相同含义。",
        source="民法典", article_no="第466条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同的订立 ──
    KnowledgeEntry(
        id="CC469", text="当事人订立合同，可以采用书面形式、口头形式或者其他形式。书面形式是合同书、信件、电报、电传、传真等可以有形地表现所载内容的形式。以电子数据交换、电子邮件等方式能够有形地表现所载内容，并可以随时调取查用的数据电文，视为书面形式。",
        source="民法典", article_no="第469条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC470", text="合同的内容由当事人约定，一般包括下列条款：（一）当事人的姓名或者名称和住所；（二）标的；（三）数量；（四）质量；（五）价款或者报酬；（六）履行期限、地点和方式；（七）违约责任；（八）解决争议的方法。当事人可以参照各类合同的示范文本订立合同。",
        source="民法典", article_no="第470条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC472", text="要约是希望与他人订立合同的意思表示，该意思表示应当符合下列条件：（一）内容具体确定；（二）表明经受要约人承诺，要约人即受该意思表示约束。",
        source="民法典", article_no="第472条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC483", text="承诺生效时合同成立，但是法律另有规定或者当事人另有约定的除外。",
        source="民法典", article_no="第483条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC490", text="当事人采用合同书形式订立合同的，自当事人均签名、盖章或者按指印时合同成立。在签名、盖章或者按指印之前，当事人一方已经履行主要义务，对方接受时，该合同成立。",
        source="民法典", article_no="第490条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 格式条款 ──
    KnowledgeEntry(
        id="CC496", text="格式条款是当事人为了重复使用而预先拟定，并在订立合同时未与对方协商的条款。采用格式条款订立合同的，提供格式条款的一方应当遵循公平原则确定当事人之间的权利和义务，并采取合理的方式提示对方注意免除或者减轻其责任等与对方有重大利害关系的条款，按照对方的要求，对该条款予以说明。提供格式条款的一方未履行提示或者说明义务，致使对方没有注意或者理解与其有重大利害关系的条款的，对方可以主张该条款不成为合同的内容。",
        source="民法典", article_no="第496条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC497", text="有下列情形之一的，该格式条款无效：（一）具有本法第一编第六章第三节和本法第五百零六条规定的无效情形；（二）提供格式条款一方不合理地免除或者减轻其责任、加重对方责任、限制对方主要权利；（三）提供格式条款一方排除对方主要权利。",
        source="民法典", article_no="第497条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC498", text="对格式条款的理解发生争议的，应当按照通常理解予以解释。对格式条款有两种以上解释的，应当作出不利于提供格式条款一方的解释。格式条款和非格式条款不一致的，应当采用非格式条款。",
        source="民法典", article_no="第498条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同效力 ──
    KnowledgeEntry(
        id="CC502", text="依法成立的合同，自成立时生效，但是法律另有规定或者当事人另有约定的除外。依照法律、行政法规的规定，合同应当办理批准等手续的，依照其规定。",
        source="民法典", article_no="第502条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC506", text="合同中的下列免责条款无效：（一）造成对方人身损害的；（二）因故意或者重大过失造成对方财产损失的。",
        source="民法典", article_no="第506条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同履行 ──
    KnowledgeEntry(
        id="CC509", text="当事人应当按照约定全面履行自己的义务。当事人应当遵循诚信原则，根据合同的性质、目的和交易习惯履行通知、协助、保密等义务。当事人在履行合同过程中，应当避免浪费资源、污染环境和破坏生态。",
        source="民法典", article_no="第509条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC510", text="合同生效后，当事人就质量、价款或者报酬、履行地点等内容没有约定或者约定不明确的，可以协议补充；不能达成补充协议的，按照合同相关条款或者交易习惯确定。",
        source="民法典", article_no="第510条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC511", text="当事人就有关合同内容约定不明确，依据前条规定仍不能确定的，适用下列规定：（一）质量要求不明确的，按照强制性国家标准履行；没有强制性国家标准的，按照推荐性国家标准履行；没有推荐性国家标准的，按照行业标准履行；没有国家标准、行业标准的，按照通常标准或者符合合同目的的特定标准履行。（二）价款或者报酬不明确的，按照订立合同时履行地的市场价格履行；依法应当执行政府定价或者政府指导价的，依照规定履行。（三）履行地点不明确，给付货币的，在接受货币一方所在地履行；交付不动产的，在不动产所在地履行；其他标的，在履行义务一方所在地履行。（四）履行期限不明确的，债务人可以随时履行，债权人也可以随时请求履行，但是应当给对方必要的准备时间。（五）履行方式不明确的，按照有利于实现合同目的的方式履行。（六）履行费用的负担不明确的，由履行义务一方负担。",
        source="民法典", article_no="第511条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC525", text="当事人互负债务，没有先后履行顺序的，应当同时履行。一方在对方履行之前有权拒绝其履行请求。一方在对方履行债务不符合约定时，有权拒绝其相应的履行请求。",
        source="民法典", article_no="第525条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC526", text="当事人互负债务，有先后履行顺序，应当先履行债务一方未履行的，后履行一方有权拒绝其履行请求。先履行一方履行债务不符合约定的，后履行一方有权拒绝其相应的履行请求。",
        source="民法典", article_no="第526条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC527", text="应当先履行债务的当事人，有确切证据证明对方有下列情形之一的，可以中止履行：（一）经营状况严重恶化；（二）转移财产、抽逃资金，以逃避债务；（三）丧失商业信誉；（四）有丧失或者可能丧失履行债务能力的其他情形。当事人没有确切证据中止履行的，应当承担违约责任。",
        source="民法典", article_no="第527条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同保全 ──
    KnowledgeEntry(
        id="CC535", text="因债务人怠于行使其债权或者与该债权有关的从权利，影响债权人的到期债权实现的，债权人可以向人民法院请求以自己的名义代位行使债务人对相对人的权利，但是该权利专属于债务人自身的除外。",
        source="民法典", article_no="第535条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC538", text="债务人以放弃其债权、放弃债权担保、无偿转让财产等方式无偿处分财产权益，或者恶意延长其到期债权的履行期限，影响债权人的债权实现的，债权人可以请求人民法院撤销债务人的行为。",
        source="民法典", article_no="第538条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同变更与转让 ──
    KnowledgeEntry(
        id="CC543", text="当事人协商一致，可以变更合同。",
        source="民法典", article_no="第543条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC545", text="债权人可以将债权的全部或者部分转让给第三人，但是有下列情形之一的除外：（一）根据债权性质不得转让；（二）按照当事人约定不得转让；（三）依照法律规定不得转让。当事人约定非金钱债权不得转让的，不得对抗善意第三人。",
        source="民法典", article_no="第545条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC551", text="债务人将债务的全部或者部分转移给第三人的，应当经债权人同意。债务人或者第三人可以催告债权人在合理期限内予以同意，债权人未作表示的，视为不同意。",
        source="民法典", article_no="第551条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 合同终止 ──
    KnowledgeEntry(
        id="CC557", text="有下列情形之一的，债权债务终止：（一）债务已经履行；（二）债务相互抵销；（三）债务人依法将标的物提存；（四）债权人免除债务；（五）债权债务同归于一人；（六）法律规定或者当事人约定终止的其他情形。合同解除的，该合同的权利义务关系终止。",
        source="民法典", article_no="第557条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC562", text="当事人协商一致，可以解除合同。当事人可以约定一方解除合同的事由。解除合同的事由发生时，解除权人可以解除合同。",
        source="民法典", article_no="第562条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC563", text="有下列情形之一的，当事人可以解除合同：（一）因不可抗力致使不能实现合同目的；（二）在履行期限届满前，当事人一方明确表示或者以自己的行为表明不履行主要债务；（三）当事人一方迟延履行主要债务，经催告后在合理期限内仍未履行；（四）当事人一方迟延履行债务或者有其他违约行为致使不能实现合同目的；（五）法律规定的其他情形。以持续履行的债务为内容的不定期合同，当事人可以随时解除合同，但是应当在合理期限之前通知对方。",
        source="民法典", article_no="第563条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC564", text="法律规定或者当事人约定解除权行使期限，期限届满当事人不行使的，该权利消灭。法律没有规定或者当事人没有约定解除权行使期限，自解除权人知道或者应当知道解除事由之日起一年内不行使，或者经对方催告后在合理期限内不行使的，该权利消灭。",
        source="民法典", article_no="第564条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC566", text="合同解除后，尚未履行的，终止履行；已经履行的，根据履行情况和合同性质，当事人可以请求恢复原状或者采取其他补救措施，并有权请求赔偿损失。合同因违约解除的，解除权人可以请求违约方承担违约责任，但是当事人另有约定的除外。",
        source="民法典", article_no="第566条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    # ── 违约责任 ──
    KnowledgeEntry(
        id="CC577", text="当事人一方不履行合同义务或者履行合同义务不符合约定的，应当承担继续履行、采取补救措施或者赔偿损失等违约责任。",
        source="民法典", article_no="第577条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC580", text="当事人一方不履行非金钱债务或者履行非金钱债务不符合约定的，对方可以请求履行，但是有下列情形之一的除外：（一）法律上或者事实上不能履行；（二）债务的标的不适于强制履行或者履行费用过高；（三）债权人在合理期限内未请求履行。有前款规定的除外情形之一，致使不能实现合同目的的，人民法院或者仲裁机构可以根据当事人的请求终止合同权利义务关系，但是不影响违约责任的承担。",
        source="民法典", article_no="第580条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC584", text="当事人一方不履行合同义务或者履行合同义务不符合约定，造成对方损失的，损失赔偿额应当相当于因违约所造成的损失，包括合同履行后可以获得的利益；但是，不得超过违约方订立合同时预见到或者应当预见到的因违约可能造成的损失。",
        source="民法典", article_no="第584条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC585", text="当事人可以约定一方违约时应当根据违约情况向对方支付一定数额的违约金，也可以约定因违约产生的损失赔偿额的计算方法。约定的违约金低于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以增加；约定的违约金过分高于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以适当减少。当事人就迟延履行约定违约金的，违约方支付违约金后，还应当履行债务。",
        source="民法典", article_no="第585条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC586", text="当事人可以约定一方向对方给付定金作为债权的担保。定金合同自实际交付定金时成立。定金的数额由当事人约定；但是，不得超过主合同标的额百分之二十，超过部分不产生定金的效力。实际交付的定金数额多于或者少于约定数额的，视为变更约定的定金数额。",
        source="民法典", article_no="第586条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC587", text="债务人履行债务的，定金应当抵作价款或者收回。给付定金的一方不履行债务或者履行债务不符合约定，致使不能实现合同目的的，无权请求返还定金；收受定金的一方不履行债务或者履行债务不符合约定，致使不能实现合同目的的，应当双倍返还定金。",
        source="民法典", article_no="第587条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC588", text="当事人既约定违约金，又约定定金的，一方违约时，对方可以选择适用违约金或者定金条款。定金不足以弥补一方违约造成的损失的，对方可以请求赔偿超过定金数额的损失。",
        source="民法典", article_no="第588条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC590", text="当事人一方因不可抗力不能履行合同的，根据不可抗力的影响，部分或者全部免除责任，但是法律另有规定的除外。因不可抗力不能履行合同的，应当及时通知对方，以减轻可能给对方造成的损失，并应当在合理期限内提供证明。当事人迟延履行后发生不可抗力的，不免除其违约责任。",
        source="民法典", article_no="第590条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC591", text="当事人一方违约后，对方应当采取适当措施防止损失的扩大；没有采取适当措施致使损失扩大的，不得就扩大的损失请求赔偿。当事人因防止损失扩大而支出的合理费用，由违约方负担。",
        source="民法典", article_no="第591条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC533", text="合同成立后，合同的基础条件发生了当事人在订立合同时无法预见的、不属于商业风险的重大变化，继续履行合同对于当事人一方明显不公平的，受不利影响的当事人可以与对方重新协商；在合理期限内协商不成的，当事人可以请求人民法院或者仲裁机构变更或者解除合同。人民法院或者仲裁机构应当结合案件的实际情况，根据公平原则变更或者解除合同。",
        source="民法典", article_no="第533条", knowledge_type="law", contract_type="通用",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 买卖合同
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_SALES: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC595", text="买卖合同是出卖人转移标的物的所有权于买受人，买受人支付价款的合同。",
        source="民法典", article_no="第595条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC596", text="买卖合同的内容一般包括标的物的名称、数量、质量、价款、履行期限、履行地点和方式、包装方式、检验标准和方法、结算方式、合同使用的文字及其效力等条款。",
        source="民法典", article_no="第596条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC598", text="出卖人应当履行向买受人交付标的物或者交付提取标的物的单证，并转移标的物所有权的义务。",
        source="民法典", article_no="第598条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC604", text="标的物毁损、灭失的风险，在标的物交付之前由出卖人承担，交付之后由买受人承担，但是法律另有规定或者当事人另有约定的除外。",
        source="民法典", article_no="第604条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC610", text="出卖人根本违约，致使不能实现合同目的的，买受人可以解除合同。",
        source="民法典", article_no="第610条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC612", text="出卖人就交付的标的物，负有保证第三人对该标的物不享有任何权利的义务，但是法律另有规定的除外。",
        source="民法典", article_no="第612条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC617", text="出卖人交付的标的物不符合质量要求的，买受人可以依据本法第五百八十二条至第五百八十四条的规定请求承担违约责任。",
        source="民法典", article_no="第617条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC620", text="买受人收到标的物时应当在约定的检验期限内检验。没有约定检验期限的，应当及时检验。",
        source="民法典", article_no="第620条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC621", text="当事人约定检验期限的，买受人应当在检验期限内将标的物的数量或者质量不符合约定的情形通知出卖人。买受人怠于通知的，视为标的物的数量或者质量符合约定。",
        source="民法典", article_no="第621条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC626", text="买受人应当按照约定的数额和支付方式支付价款。对价款的支付时间没有约定或者约定不明确，依照本法第五百一十条的规定仍不能确定的，买受人应当在收到标的物或者提取标的物单证的同时支付。",
        source="民法典", article_no="第626条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC641", text="当事人可以在买卖合同中约定买受人未履行支付价款或者其他义务的，标的物的所有权属于出卖人。出卖人对标的物保留的所有权，未经登记，不得对抗善意第三人。",
        source="民法典", article_no="第641条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 租赁合同
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_LEASE: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC703", text="租赁合同是出租人将租赁物交付承租人使用、收益，承租人支付租金的合同。",
        source="民法典", article_no="第703条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC704", text="租赁合同的内容一般包括租赁物的名称、数量、用途、租赁期限、租金及其支付期限和方式、租赁物维修等条款。",
        source="民法典", article_no="第704条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC705", text="租赁期限不得超过二十年。超过二十年的，超过部分无效。租赁期限届满，当事人可以续订租赁合同；但是，约定的租赁期限自续订之日起不得超过二十年。",
        source="民法典", article_no="第705条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC707", text="租赁期限六个月以上的，应当采用书面形式。当事人未采用书面形式，无法确定租赁期限的，视为不定期租赁。",
        source="民法典", article_no="第707条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC708", text="出租人应当按照约定将租赁物交付承租人，并在租赁期限内保持租赁物符合约定的用途。",
        source="民法典", article_no="第708条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC712", text="出租人应当履行租赁物的维修义务，但是当事人另有约定的除外。",
        source="民法典", article_no="第712条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC715", text="承租人经出租人同意，可以对租赁物进行改善或者增设他物。承租人未经出租人同意，对租赁物进行改善或者增设他物的，出租人可以请求承租人恢复原状或者赔偿损失。",
        source="民法典", article_no="第715条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC716", text="承租人经出租人同意，可以将租赁物转租给第三人。承租人转租的，承租人与出租人之间的租赁合同继续有效；第三人造成租赁物损失的，承租人应当赔偿损失。承租人未经出租人同意转租的，出租人可以解除合同。",
        source="民法典", article_no="第716条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC717", text="承租人经出租人同意将租赁物转租给第三人，转租期限超过承租人剩余租赁期限的，超过部分的约定对出租人不具有法律约束力，但是出租人与承租人另有约定的除外。",
        source="民法典", article_no="第717条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC722", text="承租人无正当理由未支付或者迟延支付租金的，出租人可以请求承租人在合理期限内支付；承租人逾期不支付的，出租人可以解除合同。",
        source="民法典", article_no="第722条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC725", text="租赁物在承租人按照租赁合同占有期限内发生所有权变动的，不影响租赁合同的效力。",
        source="民法典", article_no="第725条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC726", text="出租人出卖租赁房屋的，应当在出卖之前的合理期限内通知承租人，承租人享有以同等条件优先购买的权利；但是，房屋按份共有人行使优先购买权或者出租人将房屋出卖给近亲属的除外。出租人履行通知义务后，承租人在十五日内未明确表示购买的，视为承租人放弃优先购买权。",
        source="民法典", article_no="第726条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC733", text="租赁期限届满，承租人应当返还租赁物。返还的租赁物应当符合按照约定或者根据租赁物的性质使用后的状态。",
        source="民法典", article_no="第733条", knowledge_type="law", contract_type="租赁类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 借款合同
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_LOAN: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC667", text="借款合同是借款人向贷款人借款，到期返还借款并支付利息的合同。",
        source="民法典", article_no="第667条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC668", text="借款合同应当采用书面形式，但是自然人之间借款另有约定的除外。借款合同的内容一般包括借款种类、币种、用途、数额、利率、期限和还款方式等条款。",
        source="民法典", article_no="第668条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC670", text="借款的利息不得预先在本金中扣除。利息预先在本金中扣除的，应当按照实际借款数额返还借款并计算利息。",
        source="民法典", article_no="第670条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC676", text="借款人未按照约定的期限返还借款的，应当按照约定或者国家有关规定支付逾期利息。",
        source="民法典", article_no="第676条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC680", text="禁止高利放贷，借款的利率不得违反国家有关规定。借款合同对支付利息没有约定的，视为没有利息。借款合同对支付利息约定不明确，当事人不能达成补充协议的，按照当地或者当事人的交易方式、交易习惯、市场利率等因素确定利息；自然人之间借款的，视为没有利息。",
        source="民法典", article_no="第680条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 保证合同
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_GUARANTEE: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC681", text="保证合同是为保障债权的实现，保证人和债权人约定，当债务人不履行到期债务或者发生当事人约定的情形时，保证人履行债务或者承担责任的合同。",
        source="民法典", article_no="第681条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC686", text="保证的方式包括一般保证和连带责任保证。当事人在保证合同中对保证方式没有约定或者约定不明确的，按照一般保证承担保证责任。",
        source="民法典", article_no="第686条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC687", text="当事人在保证合同中约定，债务人不能履行债务时，由保证人承担保证责任的，为一般保证。一般保证的保证人在主合同纠纷未经审判或者仲裁，并就债务人财产依法强制执行仍不能履行债务前，有权拒绝向债权人承担保证责任。",
        source="民法典", article_no="第687条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC688", text="当事人在保证合同中约定保证人和债务人对债务承担连带责任的，为连带责任保证。连带责任保证的债务人不履行到期债务或者发生当事人约定的情形时，债权人可以请求债务人履行债务，也可以请求保证人在其保证范围内承担保证责任。",
        source="民法典", article_no="第688条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC692", text="保证期间是确定保证人承担保证责任的期间，不发生中止、中断和延长。债权人与保证人可以约定保证期间；但是约定的保证期间早于主债务履行期限或者与主债务履行期限同时届满的，视为没有约定；没有约定或者约定不明确的，保证期间为主债务履行期限届满之日起六个月。",
        source="民法典", article_no="第692条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC693", text="一般保证的债权人未在保证期间对债务人提起诉讼或者申请仲裁的，保证人不再承担保证责任。连带责任保证的债权人未在保证期间请求保证人承担保证责任的，保证人不再承担保证责任。",
        source="民法典", article_no="第693条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 服务合同（承揽/委托/技术）
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_SERVICE: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC770", text="承揽合同是承揽人按照定作人的要求完成工作，交付工作成果，定作人支付报酬的合同。承揽包括加工、定作、修理、复制、测试、检验等工作。",
        source="民法典", article_no="第770条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC778", text="承揽工作需要定作人协助的，定作人有协助的义务。定作人不履行协助义务致使承揽工作不能完成的，承揽人可以催告定作人在合理期限内履行义务，并可以顺延履行期限；定作人逾期不履行的，承揽人可以解除合同。",
        source="民法典", article_no="第778条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC781", text="承揽人交付的工作成果不符合质量要求的，定作人可以合理选择请求承揽人承担修理、重作、减少报酬、赔偿损失等违约责任。",
        source="民法典", article_no="第781条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC780", text="承揽人完成工作的，应当向定作人交付工作成果，并提交必要的技术资料和有关质量证明。定作人应当验收该工作成果。",
        source="民法典", article_no="第780条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC787", text="定作人在承揽人完成工作前可以随时解除合同，造成承揽人损失的，应当赔偿损失。",
        source="民法典", article_no="第787条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC843", text="技术合同是当事人就技术开发、转让、许可、咨询或者服务订立的确立相互之间权利和义务的合同。",
        source="民法典", article_no="第843条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC861", text="委托开发完成的发明创造，除当事人另有约定外，申请专利的权利属于研究开发人。研究开发人取得专利权的，委托人可以免费实施该专利。研究开发人转让专利申请权的，委托人享有以同等条件优先受让的权利。",
        source="民法典", article_no="第861条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 劳动合同法
# ═══════════════════════════════════════════════════════════════════════════════

LABOR_CONTRACT_LAW: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="LCL7", text="用人单位自用工之日起即与劳动者建立劳动关系。用人单位应当建立职工名册备查。",
        source="劳动合同法", article_no="第7条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL4", text="用人单位应当依法建立和完善劳动规章制度，保障劳动者享有劳动权利、履行劳动义务。用人单位在制定、修改或者决定有关劳动报酬、工作时间、休息休假、劳动安全卫生、保险福利、职工培训、劳动纪律以及劳动定额管理等直接涉及劳动者切身利益的规章制度或者重大事项时，应当经职工代表大会或者全体职工讨论，提出方案和意见，与工会或者职工代表平等协商确定。在规章制度和重大事项决定实施过程中，工会或者职工认为不适当的，有权向用人单位提出，通过协商予以修改完善。用人单位应当将直接涉及劳动者切身利益的规章制度和重大事项决定公示，或者告知劳动者。",
        source="劳动合同法", article_no="第4条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL10", text="建立劳动关系，应当订立书面劳动合同。已建立劳动关系，未同时订立书面劳动合同的，应当自用工之日起一个月内订立书面劳动合同。用人单位与劳动者在用工前订立劳动合同的，劳动关系自用工之日起建立。",
        source="劳动合同法", article_no="第10条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL14", text="无固定期限劳动合同，是指用人单位与劳动者约定无确定终止时间的劳动合同。劳动者在该用人单位连续工作满十年的，应当订立无固定期限劳动合同。",
        source="劳动合同法", article_no="第14条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL19", text="劳动合同期限三个月以上不满一年的，试用期不得超过一个月；劳动合同期限一年以上不满三年的，试用期不得超过二个月；三年以上固定期限和无固定期限的劳动合同，试用期不得超过六个月。同一用人单位与同一劳动者只能约定一次试用期。以完成一定工作任务为期限的劳动合同或者劳动合同期限不满三个月的，不得约定试用期。",
        source="劳动合同法", article_no="第19条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL20", text="劳动者在试用期的工资不得低于本单位相同岗位最低档工资或者劳动合同约定工资的百分之八十，并不得低于用人单位所在地的最低工资标准。",
        source="劳动合同法", article_no="第20条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL22", text="用人单位为劳动者提供专项培训费用，对其进行专业技术培训的，可以与该劳动者订立协议，约定服务期。劳动者违反服务期约定的，应当按照约定向用人单位支付违约金。违约金的数额不得超过用人单位提供的培训费用。用人单位要求劳动者支付的违约金不得超过服务期尚未履行部分所应分摊的培训费用。",
        source="劳动合同法", article_no="第22条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL23", text="用人单位与劳动者可以在劳动合同中约定保守用人单位的商业秘密和与知识产权相关的保密事项。对负有保密义务的劳动者，用人单位可以在劳动合同或者保密协议中与劳动者约定竞业限制条款，并约定在解除或者终止劳动合同后，在竞业限制期限内按月给予劳动者经济补偿。劳动者违反竞业限制约定的，应当按照约定向用人单位支付违约金。",
        source="劳动合同法", article_no="第23条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL24", text="竞业限制的人员限于用人单位的高级管理人员、高级技术人员和其他负有保密义务的人员。竞业限制的范围、地域、期限由用人单位与劳动者约定，竞业限制的约定不得违反法律、法规的规定。在解除或者终止劳动合同后，前款规定的人员到与本单位生产或者经营同类产品、从事同类业务的有竞争关系的其他用人单位，或者自己开业生产或者经营同类产品、从事同类业务的竞业限制期限，不得超过二年。",
        source="劳动合同法", article_no="第24条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL25", text="除本法第二十二条和第二十三条规定的情形外，用人单位不得与劳动者约定由劳动者承担违约金。",
        source="劳动合同法", article_no="第25条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL37", text="劳动者提前三十日以书面形式通知用人单位，可以解除劳动合同。劳动者在试用期内提前三日通知用人单位，可以解除劳动合同。",
        source="劳动合同法", article_no="第37条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL38", text="用人单位有下列情形之一的，劳动者可以解除劳动合同：（一）未按照劳动合同约定提供劳动保护或者劳动条件的；（二）未及时足额支付劳动报酬的；（三）未依法为劳动者缴纳社会保险费的；（四）用人单位的规章制度违反法律、法规的规定，损害劳动者权益的；（五）因本法第二十六条第一款规定的情形致使劳动合同无效的。",
        source="劳动合同法", article_no="第38条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL39", text="劳动者有下列情形之一的，用人单位可以解除劳动合同：（一）在试用期间被证明不符合录用条件的；（二）严重违反用人单位的规章制度的；（三）严重失职，营私舞弊，给用人单位造成重大损害的；（四）劳动者同时与其他用人单位建立劳动关系，对完成本单位的工作任务造成严重影响，或者经用人单位提出，拒不改正的；（五）因本法第二十六条第一款第一项规定的情形致使劳动合同无效的；（六）被依法追究刑事责任的。",
        source="劳动合同法", article_no="第39条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL40", text="有下列情形之一的，用人单位提前三十日以书面形式通知劳动者本人或者额外支付劳动者一个月工资后，可以解除劳动合同：（一）劳动者患病或者非因工负伤，在规定的医疗期满后不能从事原工作，也不能从事由用人单位另行安排的工作的；（二）劳动者不能胜任工作，经过培训或者调整工作岗位，仍不能胜任工作的；（三）劳动合同订立时所依据的客观情况发生重大变化，致使劳动合同无法履行，经用人单位与劳动者协商，未能就变更劳动合同内容达成协议的。",
        source="劳动合同法", article_no="第40条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL42", text="劳动者有下列情形之一的，用人单位不得依照本法第四十条、第四十一条的规定解除劳动合同：（一）从事接触职业病危害作业的劳动者未进行离岗前职业健康检查，或者疑似职业病病人在诊断或者医学观察期间的；（二）在本单位患职业病或者因工负伤并被确认丧失或者部分丧失劳动能力的；（三）患病或者非因工负伤，在规定的医疗期内的；（四）女职工在孕期、产期、哺乳期的；（五）在本单位连续工作满十五年，且距法定退休年龄不足五年的。",
        source="劳动合同法", article_no="第42条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL46", text="有下列情形之一的，用人单位应当向劳动者支付经济补偿：（一）劳动者依照本法第三十八条规定解除劳动合同的；（二）用人单位依照本法第三十六条规定向劳动者提出解除劳动合同并与劳动者协商一致解除劳动合同的；（三）用人单位依照本法第四十条规定解除劳动合同的；（四）用人单位依照本法第四十一条第一款规定解除劳动合同的；（五）除用人单位维持或者提高劳动合同约定条件续订劳动合同，劳动者不同意续订的情形外，依照本法第四十四条第一项规定终止固定期限劳动合同的；（六）依照本法第四十四条第四项、第五项规定终止劳动合同的。",
        source="劳动合同法", article_no="第46条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL47", text="经济补偿按劳动者在本单位工作的年限，每满一年支付一个月工资的标准向劳动者支付。六个月以上不满一年的，按一年计算；不满六个月的，向劳动者支付半个月工资的经济补偿。劳动者月工资高于用人单位所在直辖市、设区的市级人民政府公布的本地区上年度职工月平均工资三倍的，向其支付经济补偿的标准按职工月平均工资三倍的数额支付，向其支付经济补偿的年限最高不超过十二年。",
        source="劳动合同法", article_no="第47条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL82", text="用人单位自用工之日起超过一个月不满一年未与劳动者订立书面劳动合同的，应当向劳动者每月支付二倍的工资。用人单位违反本法规定不与劳动者订立无固定期限劳动合同的，自应当订立无固定期限劳动合同之日起向劳动者每月支付二倍的工资。",
        source="劳动合同法", article_no="第82条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL87", text="用人单位违反本法规定解除或者终止劳动合同的，应当依照本法第四十七条规定的经济补偿标准的二倍向劳动者支付赔偿金。",
        source="劳动合同法", article_no="第87条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL17", text="劳动合同应当具备以下条款：（一）用人单位的名称、住所和法定代表人或者主要负责人；（二）劳动者的姓名、住址和居民身份证或者其他有效身份证件号码；（三）劳动合同期限；（四）工作内容和工作地点；（五）工作时间和休息休假；（六）劳动报酬；（七）社会保险；（八）劳动保护、劳动条件和职业危害防护；（九）法律、法规规定应当纳入劳动合同的其他事项。劳动合同除前款规定的必备条款外，用人单位与劳动者可以约定试用期、培训、保守秘密、补充保险和福利待遇等其他事项。",
        source="劳动合同法", article_no="第17条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL21", text="在试用期中，除劳动者有本法第三十九条和第四十条第一项、第二项规定的情形外，用人单位不得解除劳动合同。用人单位在试用期解除劳动合同的，应当向劳动者说明理由。",
        source="劳动合同法", article_no="第21条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL35", text="用人单位与劳动者协商一致，可以变更劳动合同约定的内容。变更劳动合同，应当采用书面形式。变更后的劳动合同文本由用人单位和劳动者各执一份。",
        source="劳动合同法", article_no="第35条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL36", text="用人单位与劳动者协商一致，可以解除劳动合同。",
        source="劳动合同法", article_no="第36条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL48", text="用人单位违反本法规定解除或者终止劳动合同，劳动者要求继续履行劳动合同的，用人单位应当继续履行；劳动者不要求继续履行劳动合同或者劳动合同已经不能继续履行的，用人单位应当依照本法第八十七条规定支付赔偿金。",
        source="劳动合同法", article_no="第48条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL50", text="用人单位应当在解除或者终止劳动合同时出具解除或者终止劳动合同的证明，并在十五日内为劳动者办理档案和社会保险关系转移手续。劳动者应当按照双方约定，办理工作交接。用人单位依照本法有关规定应当向劳动者支付经济补偿的，在办结工作交接时支付。用人单位对已经解除或者终止的劳动合同的文本，至少保存二年备查。",
        source="劳动合同法", article_no="第50条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
    KnowledgeEntry(
        id="LCL90", text="劳动者违反本法规定解除劳动合同，或者违反劳动合同中约定的保密义务或者竞业限制，给用人单位造成损失的，应当承担赔偿责任。",
        source="劳动合同法", article_no="第90条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2008-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 劳动法 / 社会保险法
# ═══════════════════════════════════════════════════════════════════════════════

LABOR_LAW_SUPPLEMENT: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="LL72", text="用人单位和劳动者必须依法参加社会保险，缴纳社会保险费。",
        source="劳动法", article_no="第72条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="1995-01-01",
    ),
    KnowledgeEntry(
        id="SIL58", text="用人单位应当自用工之日起三十日内为其职工向社会保险经办机构申请办理社会保险登记。未办理社会保险登记的，由社会保险经办机构核定其应当缴纳的社会保险费。自愿参加社会保险的无雇工的个体工商户、未在用人单位参加社会保险的非全日制从业人员以及其他灵活就业人员，应当向社会保险经办机构申请办理社会保险登记。国家建立全国统一的个人社会保障号码。个人社会保障号码为公民身份号码。",
        source="社会保险法", article_no="第58条", knowledge_type="law", contract_type="劳动人事类",
        effective_date="2011-07-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 最高人民法院 · 担保制度解释（2021）
# ═══════════════════════════════════════════════════════════════════════════════

GUARANTEE_INTERPRETATION: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="GI25", text="当事人在保证合同中约定了保证人在债务人不能履行债务或者无力偿还债务时才承担保证责任等类似内容，具有债务人应当先承担责任的意思表示的，人民法院应当将其认定为一般保证。当事人在保证合同中约定了保证人在债务人不履行债务或者未偿还债务时即承担保证责任、无条件承担保证责任等类似内容，不具有债务人应当先承担责任的意思表示的，人民法院应当将其认定为连带责任保证。",
        source="担保制度解释", article_no="第25条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="GI32", text="保证合同约定保证人承担保证责任直至主债务本息还清时为止等类似内容的，视为约定不明，保证期间为主债务履行期限届满之日起六个月。",
        source="担保制度解释", article_no="第32条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民法典 · 合同编 · 建设工程合同
# ═══════════════════════════════════════════════════════════════════════════════

CIVIL_CODE_CONSTRUCTION: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CC788", text="建设工程合同是承包人进行工程建设，发包人支付价款的合同。建设工程合同包括工程勘察、设计、施工合同。",
        source="民法典", article_no="第788条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC791", text="发包人可以与总承包人订立建设工程合同，也可以分别与勘察人、设计人、施工人订立勘察、设计、施工承包合同。发包人不得将应当由一个承包人完成的建设工程支解成若干部分发包给数个承包人。",
        source="民法典", article_no="第791条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC793", text="建设工程施工合同无效，但是建设工程经验收合格的，可以参照合同关于工程价款的约定折价补偿承包人。",
        source="民法典", article_no="第793条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC796", text="建设工程实行监理的，发包人应当与监理人采用书面形式订立委托监理合同。发包人与监理人的权利和义务以及法律责任，应当依照本编委托合同以及其他有关法律、行政法规的规定。",
        source="民法典", article_no="第796条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC799", text="建设工程竣工后，发包人应当根据施工图纸及说明书、国家颁发的施工验收规范和质量检验标准及时进行验收。验收合格的，发包人应当按照约定支付价款，并接收该建设工程。",
        source="民法典", article_no="第799条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC801", text="因施工人的原因致使建设工程质量不符合约定的，发包人有权请求施工人在合理期限内无偿修理或者返工、改建。经过修理或者返工、改建后，造成逾期交付的，施工人应当承担违约责任。",
        source="民法典", article_no="第801条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC803", text="发包人未按照约定的时间和要求提供原材料、设备、场地、资金、技术资料的，承包人可以顺延工程日期，并有权请求赔偿停工、窝工等损失。",
        source="民法典", article_no="第803条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC806", text="承包人将建设工程转包、违法分包的，发包人可以解除合同。发包人提供的主要建筑材料、建筑构配件和设备不符合强制性标准或者不履行协助义务，致使承包人无法施工，经催告后在合理期限内仍未履行相应义务的，承包人可以解除合同。",
        source="民法典", article_no="第806条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="CC807", text="发包人未按照约定支付价款的，承包人可以催告发包人在合理期限内支付价款。发包人逾期不支付的，除根据建设工程的性质不宜折价、拍卖外，承包人可以与发包人协议将该工程折价，也可以请求人民法院将该工程依法拍卖。建设工程的价款就该工程折价或者拍卖的价款优先受偿。",
        source="民法典", article_no="第807条", knowledge_type="law", contract_type="服务类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 公司法 · 股权转让与公司治理
# ═══════════════════════════════════════════════════════════════════════════════

COMPANY_LAW: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="CL71", text="有限责任公司的股东之间可以相互转让其全部或者部分股权。股东向股东以外的人转让股权的，应当经其他股东过半数同意。股东应就其股权转让事项书面通知其他股东征求同意，其他股东自接到书面通知之日起满三十日未答复的，视为同意转让。其他股东半数以上不同意转让的，不同意的股东应当购买该转让的股权；不购买的，视为同意转让。",
        source="公司法", article_no="第71条", knowledge_type="law", contract_type="股权投资类",
        effective_date="2024-07-01",
    ),
    KnowledgeEntry(
        id="CL72", text="人民法院依照法律规定的强制执行程序转让股东的股权时，应当通知公司及全体股东，其他股东在同等条件下有优先购买权。其他股东自人民法院通知之日起满二十日不行使优先购买权的，视为放弃优先购买权。",
        source="公司法", article_no="第72条", knowledge_type="law", contract_type="股权投资类",
        effective_date="2024-07-01",
    ),
    KnowledgeEntry(
        id="CL84", text="股东可以用货币出资，也可以用实物、知识产权、土地使用权、股权、债权等可以用货币估价并可以依法转让的非货币财产作价出资；但是，法律、行政法规规定不得作为出资的财产除外。对作为出资的非货币财产应当评估作价，核实财产，不得高估或者低估作价。",
        source="公司法", article_no="第48条", knowledge_type="law", contract_type="股权投资类",
        effective_date="2024-07-01",
    ),
    KnowledgeEntry(
        id="CL25", text="公司股东会、董事会的决议内容违反法律、行政法规的无效。股东会、董事会的会议召集程序、表决方式违反法律、行政法规或者公司章程，或者决议内容违反公司章程的，股东自决议作出之日起六十日内，可以请求人民法院撤销。",
        source="公司法", article_no="第25条", knowledge_type="law", contract_type="商业合作类",
        effective_date="2024-07-01",
    ),
    KnowledgeEntry(
        id="CL23", text="公司股东滥用公司法人独立地位和股东有限责任，逃避债务，严重损害公司债权人利益的，应当对公司债务承担连带责任。股东利用其控制的两个以上公司实施前款规定行为的，各公司应当对任一公司的债务承担连带责任。",
        source="公司法", article_no="第23条", knowledge_type="law", contract_type="商业合作类",
        effective_date="2024-07-01",
    ),
    KnowledgeEntry(
        id="CL59", text="股东会行使下列职权：（一）选举和更换董事、监事，决定有关董事、监事的报酬事项；（二）审议批准董事会的报告；（三）审议批准监事会的报告；（四）审议批准公司的利润分配方案和弥补亏损方案；（五）对公司增加或者减少注册资本作出决议；（六）对发行公司债券作出决议；（七）对公司合并、分立、解散、清算或者变更公司形式作出决议；（八）修改公司章程。",
        source="公司法", article_no="第59条", knowledge_type="law", contract_type="商业合作类",
        effective_date="2024-07-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 民间借贷司法解释（2020修正）
# ═══════════════════════════════════════════════════════════════════════════════

PRIVATE_LENDING_INTERPRETATION: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="PL25", text="出借人请求借款人按照合同约定利率支付利息的，人民法院应予支持，但是双方约定的利率超过合同成立时一年期贷款市场报价利率四倍的除外。前款所称'一年期贷款市场报价利率'，是指中国人民银行授权全国银行间同业拆借中心自2019年8月20日起每月发布的一年期贷款市场报价利率。",
        source="民间借贷司法解释", article_no="第25条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2020-08-20",
    ),
    KnowledgeEntry(
        id="PL24", text="借贷双方没有约定利息，出借人主张支付利息的，人民法院不予支持。自然人之间借贷对利息约定不明，出借人主张支付利息的，人民法院不予支持。除自然人之间借贷的外，借贷双方对借贷利息约定不明，出借人主张利息的，人民法院应当结合民间借贷合同的内容，并根据当地或者当事人的交易方式、交易习惯、市场报价利率等因素确定利息。",
        source="民间借贷司法解释", article_no="第24条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2020-08-20",
    ),
    KnowledgeEntry(
        id="PL28", text="借贷双方对逾期利率有约定的，从其约定，但是以不超过合同成立时一年期贷款市场报价利率四倍为限。未约定逾期利率或者约定不明的，人民法院可以区分不同情况处理：（一）既未约定借期内利率，也未约定逾期利率，出借人主张借款人自逾期还款之日起承担逾期还款违约责任的，人民法院应予支持；（二）约定了借期内利率但是未约定逾期利率，出借人主张借款人自逾期还款之日起按照借期内利率支付资金占用期间利息的，人民法院应予支持。",
        source="民间借贷司法解释", article_no="第28条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2020-08-20",
    ),
    KnowledgeEntry(
        id="PL29", text="出借人与借款人既约定了逾期利率，又约定了违约金或者其他费用，出借人可以选择主张逾期利息、违约金或者其他费用，也可以一并主张，但是总计超过合同成立时一年期贷款市场报价利率四倍的部分，人民法院不予支持。",
        source="民间借贷司法解释", article_no="第29条", knowledge_type="law", contract_type="借贷担保类",
        effective_date="2020-08-20",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 买卖合同司法解释
# ═══════════════════════════════════════════════════════════════════════════════

SALES_INTERPRETATION: list[KnowledgeEntry] = [
    KnowledgeEntry(
        id="SI12", text="买受人在检验期限内、买受人未在合理期间内或者自收到标的物之日起二年内向出卖人提出数量或者质量异议的，视为标的物的数量或者质量符合约定。当事人对检验期间未作约定，买受人签收的送货单、确认单等载明标的物数量、型号、规格的，推定买受人已经对数量和外观瑕疵进行检验，但是有相反证据足以推翻的除外。",
        source="买卖合同司法解释", article_no="第12条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="SI17", text="出卖人没有履行或者不当履行从给付义务，致使买受人不能实现合同目的，买受人主张解除合同的，人民法院应当根据民法典第五百六十三条第一款第四项的规定，予以支持。",
        source="买卖合同司法解释", article_no="第17条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
    KnowledgeEntry(
        id="SI20", text="合同约定的检验期限过短，根据标的物的性质和交易习惯，买受人在检验期限内难以完成全面检验的，该期限仅为买受人对标的物的外观瑕疵提出异议的期限。约定的检验期限或者质量保证期短于法律、行政法规规定期限的，应当以法律、行政法规规定的期限为准。",
        source="买卖合同司法解释", article_no="第20条", knowledge_type="law", contract_type="买卖交易类",
        effective_date="2021-01-01",
    ),
]

# ═══════════════════════════════════════════════════════════════════════════════
# 汇总
# ═══════════════════════════════════════════════════════════════════════════════

ALL_SEED_ENTRIES: list[KnowledgeEntry] = (
    CIVIL_CODE_GENERAL_PRINCIPLES
    + CIVIL_CODE_GENERAL
    + CIVIL_CODE_SALES
    + CIVIL_CODE_LEASE
    + CIVIL_CODE_LOAN
    + CIVIL_CODE_GUARANTEE
    + CIVIL_CODE_CONSTRUCTION
    + CIVIL_CODE_SERVICE
    + COMPANY_LAW
    + LABOR_CONTRACT_LAW
    + LABOR_LAW_SUPPLEMENT
    + PRIVATE_LENDING_INTERPRETATION
    + SALES_INTERPRETATION
    + GUARANTEE_INTERPRETATION
)


def get_seed_entries() -> list[KnowledgeEntry]:
    """获取全部种子法条。"""
    return list(ALL_SEED_ENTRIES)


def get_entry_count() -> int:
    """获取种子法条总数。"""
    return len(ALL_SEED_ENTRIES)
