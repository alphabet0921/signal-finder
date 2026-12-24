// 공부방: 타법 학습(단계별 차트, 퀴즈, 실전 연습)과 개념 정리.
// 이 화면만의 스타일이 바깥과 섞이지 않게 shadow DOM 안에 그린다. 버튼은 아래 전역 함수를 부른다.
const STUDY_CSS=`:host{--bg:#f2f4f6;--card:#fff;--line:#e5e8eb;--tx:#191f28;--sub:#4e5968;--mut:#8b95a1;--up:#f04452;--dn:#3182f6;--blue:#3182f6;--soft:#f2f4f6;--acc:#3182f6}
*{box-sizing:border-box;min-width:0}
.study{color:var(--tx);font:16px/1.5 Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo",sans-serif;letter-spacing:-.01em}
h1{font-size:26px;font-weight:700;margin:0;letter-spacing:-.03em}.meta{color:var(--mut);font-size:13px;margin-top:4px}
.chips{display:flex;gap:8px;overflow-x:auto;padding:14px 0 6px;scrollbar-width:none}.chips::-webkit-scrollbar{display:none}
.chip{flex:none;border:0;background:#fff;color:var(--sub);border-radius:999px;padding:8px 14px;font:600 14px Pretendard,sans-serif;min-height:36px}
.chip.on{background:var(--tx);color:#fff}
main{display:block;padding:6px 0}.card{background:var(--card);border-radius:22px;padding:20px;margin-bottom:12px}
.row{display:flex;justify-content:space-between;align-items:flex-end;gap:8px}
.rec{color:var(--blue);font-size:13px;font-weight:700;margin-bottom:6px}
.nm{font-weight:700;font-size:21px;letter-spacing:-.03em}.sym{color:var(--mut);font-size:13px;margin-left:6px}
.px{font-weight:700;font-size:19px;display:block;text-align:right}.up{color:var(--up)}.dn{color:var(--dn)}
.chg{font-size:14px;font-weight:600;display:block;text-align:right}
.tag{display:inline-block;font-size:12px;font-weight:600;padding:4px 9px;border-radius:8px;background:var(--soft);color:var(--sub);margin:10px 6px 0 0}
.tag.hyp{background:#fff4e6;color:#e07b00}
.story{margin:14px 0 0;padding:16px;background:#f9fafb;border-radius:16px;font-size:15px;line-height:1.7;color:#333d4b}
ul{margin:6px 0 0;padding-left:18px;color:var(--sub);font-size:14px}.cht{margin-top:12px;background:#fff;border:1px solid var(--line);border-radius:14px;padding:8px 6px 6px}.cht svg{display:block;width:100%;height:170px}.lg{display:flex;gap:10px;font-size:11px;color:var(--mut);padding:4px 4px 0;font-weight:600}
details{margin-top:12px;font-size:14px;color:var(--sub)}summary{cursor:pointer;padding:6px 0;font-weight:600;color:var(--mut)}
.chips{flex-wrap:wrap}.row2{flex-basis:100%;display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;padding-top:2px}.row2 .chip{flex:none}.chip.sm{font-size:13px;padding:6px 12px}.conf{display:inline-block;background:#fff0f1;color:#f04452;font-weight:700;font-size:13px;padding:4px 10px;border-radius:8px;margin-bottom:8px}.mh{margin-top:14px;font-weight:700;font-size:15px}.mh small{color:var(--sub);font-weight:500;margin-left:4px}.mh2{margin-top:8px;font-weight:700;font-size:13px}.scn{margin-top:10px;display:grid;gap:6px;font-size:14px;color:var(--sub)}.scn div{display:flex;gap:10px;align-items:baseline}.scn b{flex:none;font-size:13px}
.src{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.src a{color:var(--blue);text-decoration:none;font-weight:600;background:#e8f3ff;padding:6px 10px;border-radius:8px;font-size:13px}
.sec{font-weight:700;font-size:17px;margin:18px 4px 10px;display:flex;justify-content:space-between;align-items:baseline}.sec span{font-size:12px;color:var(--mut);font-weight:500}
.con{padding:16px 18px}.con p{margin:6px 0 0;color:#333d4b;font-size:15px;line-height:1.65}.nm2{font-weight:700;font-size:17px}.vl{display:inline-block;margin-top:10px;color:var(--blue);font-size:13px;font-weight:600;text-decoration:none}
.btn{width:100%;margin-top:12px;padding:15px;border-radius:16px;border:0;background:var(--soft);color:var(--sub);font:700 16px Pretendard,sans-serif;min-height:52px}
.btn.pri{background:var(--blue);color:#fff}.btn:active{filter:brightness(.95)}
.empty{color:var(--mut);text-align:center;padding:60px 10px;font-size:15px}
.banner{background:#e8f3ff;color:#1b64da;border-radius:14px;padding:12px 14px;font-size:14px;margin-bottom:12px;font-weight:500}
.err{background:#ffeeee;color:#d22030}
input{font:16px Pretendard,sans-serif}
.seg{display:flex;background:#e5e8eb;border-radius:14px;padding:4px;margin-top:14px}.seg button{flex:1;border:0;background:none;border-radius:11px;font:700 15px Pretendard,sans-serif;color:var(--sub);min-height:44px}.seg button.on{background:#fff;color:var(--tx)}
.les{display:flex;align-items:center;gap:12px;width:100%;text-align:left;border:0;background:#fff;border-radius:18px;padding:16px;margin-bottom:8px;font:inherit;color:inherit}.les>span{flex:1}.les b{display:block;font-size:17px;letter-spacing:-.02em}.les small{display:block;color:var(--sub);font-size:14px;line-height:1.5;margin-top:2px}.les i{flex:none;font-style:normal;font-size:13px;font-weight:700;color:var(--mut)}.les i.ok{color:var(--blue)}.les i.bad{color:var(--up)}
.bar{height:8px;background:#e5e8eb;border-radius:9px;overflow:hidden;margin:10px 4px 16px}.bar div{height:100%;background:var(--blue);border-radius:9px}
.back{border:0;background:none;color:var(--sub);font:600 15px Pretendard,sans-serif;padding:0 4px;min-height:44px}
.plot{position:relative;padding-top:24px}.hl{position:absolute;top:0;bottom:0;background:rgba(49,130,246,.13);border-radius:6px;min-width:10px}.hl em{position:absolute;top:0;left:50%;transform:translateX(-50%);width:20px;height:20px;border-radius:50%;background:var(--blue);color:#fff;font:700 12px/20px Pretendard,sans-serif;text-align:center}
.plt{position:relative}.mk{white-space:nowrap;position:absolute;transform:translate(-50%,-50%);font:700 12px/18px Pretendard,sans-serif;color:#fff;background:#191f28;border-radius:9px;min-width:18px;padding:0 5px;text-align:center;font-style:normal}.mk.buy{background:var(--up)}
.steps{list-style:none;padding:0;margin:14px 0 0;display:grid;gap:10px}.steps li{display:flex;gap:10px;font-size:15px;line-height:1.6;color:#333d4b}.steps em{flex:none;width:22px;height:22px;margin-top:1px;border-radius:50%;background:var(--blue);color:#fff;font:700 13px/22px Pretendard,sans-serif;text-align:center}
.core{font-size:16px;color:var(--sub);margin:4px 0 0}.trap{margin-top:14px;padding:14px 16px;background:#fff4e6;border-radius:16px;font-size:15px;line-height:1.6;color:#7a4300}.trap b{display:block;font-size:13px;color:#b85f00}
.note{font-size:13px;color:var(--mut);margin:8px 4px 0}
.ans{display:block;width:100%;text-align:left;border:2px solid transparent;background:var(--soft);border-radius:14px;padding:13px 14px;margin-top:8px;font:600 16px/1.45 Pretendard,sans-serif;color:var(--tx);min-height:50px}.ans.good{background:#e8f3ff;border-color:var(--blue);color:#1b64da}.ans.miss{background:#fff0f1;border-color:var(--up);color:#d22030}
.q{font-weight:700;font-size:19px;letter-spacing:-.02em;margin:0}.res{font-weight:700;font-size:17px;margin:18px 0 0}.big{font-size:44px;font-weight:700;letter-spacing:-.03em;line-height:1.2}
button:focus-visible{outline:3px solid #90c2ff;outline-offset:2px}
.tg{display:inline-block;font-size:13px;font-weight:600;color:var(--sub);background:var(--soft);border-radius:8px;padding:3px 8px;margin:6px 5px 0 0}`;
let ROOT=null,onStudyTitle=()=>{};
// 제목은 바깥 화면이 갖고 있고, 나머지는 shadow DOM 안에 있다
const $el=id=>id==='ttl'?{set textContent(t){onStudyTitle(t)}}:ROOT.getElementById(id);
const CONCEPTS=[
{g:'기본 철학',ch:'초절정매집차트',items:[
['차트 3요소','차트는 캔들, 이평선, 거래량만 봐요. 보조지표는 안 써요. "보조지표 차트는 공짜로 줘도 갖다 버려."','yV-BbuSMndg'],
['주포 (세력)','주가를 움직이는 큰손. 바닥에서 모으고(매집) 올려서 팔아요. 모든 개념은 "주포가 지금 모으는 중인가, 파는 중인가"를 읽는 거예요.','yV-BbuSMndg'],
['역배열에서 매집','240일선 아래로 크게 빠진 구간이 주포가 싸게 모을 수 있는 유일한 기회. 정배열은 트레이딩 구간이에요.','yV-BbuSMndg'],
['종가 기준','이평선 이탈은 장중이 아니라 종가로 판단해요.','9RWdo2lgEPM']]},
{g:'이평선',ch:'초절정매집차트',items:[
['5일선','45~60도로 가파르게 오르는 급등주의 생명선.','DikOJzgf9qY'],
['10일선','완만한 급등주의 지지선. 장중 5일선은 깨져도 진짜 급등주는 10일선을 지켜요.','VL5HBl2B9Sg'],
['20일선','중심선. 시총 1조 이상 큰 종목의 눌림 기준이고, 하락할 땐 저항선이 돼요.','83XUhcB5eBw'],
['240일선','1년 평균. 매집과 돌파의 핵심이고, 후발주는 여기서 막혀요.','UcMTmeIIA-I'],
['480일선','2년 평균. 240일선과 모여 있다가 같이 뚫는지를 봐요.','UcMTmeIIA-I'],
['훑기','240·480일선을 역망치 위꼬리로 여러 번(예 4번) 훑으면서 매물을 정리하는 것.','FTB7JCTdd0k'],
['기간조정 + 가격조정','오래 옆으로 가고 위아래로 흔들어야 개미 물량이 빠져요.','qR_5P3kG38A']]},
{g:'매집 찾기',ch:'초절정매집차트',items:[
['매집차트','세력(주포)이 오랫동안 조용히 물량을 모은 흔적이 보이는 차트. 3~6개월 이상, 길수록 좋고 5개월 이상을 선호해요.','9mIK2FpOS68'],
['조주의 단계','세력이 거래량 없이 바닥에서 물량을 모으는 단계. 240일선 아래에서 옆으로 기는 모습(역배열)이에요.','yV-BbuSMndg'],
['쌍바닥','바닥이 두 번 나오는데 오른쪽 저점이 왼쪽 저점보다 높아야 좋은 매집이에요.','9mIK2FpOS68'],
['매집봉','신저가 이후 처음 나온 대량 거래 캔들(역망치·양봉). 없으면 매집 종목에서 제외해요.','g1gs9v5O3Cc'],
['강매집','대주주 지분 약 50% 이상, 총 주식 1천만 주 미만, 꼬리 많은 차트, 6~7개월 이상 횡보, 부채비율 200% 이하인 종목.','VhN-sSmJnb4'],
['싹쓸이 매집 (품절주)','대주주 약 80%, 하루 거래가 몇 주~몇십 주뿐인 흑자 회사. 물량이 말라서 조금만 사도 튀어요.','d2lVGvnAEKs'],
['계단식 거래량','거래량이 단계적으로 커지면서 종가도 계속 높아지는 모습. 세력이 들어오는 신호예요.','TCYErJ1R_-k'],
['의미 있는 거래량','평소 3만~6만 주이던 게 120만 주 이상(20~40배)으로 터져야 의미가 있어요. 10배 하루짜리는 의미 없다고 봐요.','qR_5P3kG38A'],
['240·480일선','매집 판단의 핵심 이평선. 두 선이 모여 있을 때 한 번에 뚫어야 하고, 벌어진 상태에서 한 번에 뚫으면 실패(장대음봉)가 많아요.','rcjYU5UD7vM'],
['주봉 240주선','주봉 240주선을 돌파하면 대시세가 나와요. 그 위에서 역망치가 계속 나오면 승부 자리.','UcMTmeIIA-I']]},
{g:'캔들 용어',ch:'초절정매집차트',items:[
['역망치','위꼬리가 긴 캔들. 바닥이나 240·480일선에서 3~4번 위를 훑으면 매집 신호. 양-음-양 3일을 합치면 역망치 1개로 봐요.','yV-BbuSMndg'],
['음봉 역망치','갭 상승 뒤 밀려서 위꼬리가 생긴 음봉.','g7JrPh2bT10'],
['W 역망치','역망치가 두 개 연속으로 나오는 것 (최대 거래량 동반).','g7JrPh2bT10'],
['구라음봉','일봉은 음봉인데 3분·1분봉으로 쪼개 보면 사는 거래량이 더 많은 캔들. 다음날 시가가 밀릴 때 매수 자리.','g7JrPh2bT10'],
['풍차','거래량이 크고 위아래 꼬리가 긴 캔들(하루 진폭 20~40%). 저점 풍차는 매집, 고점 쌍풍차는 끝.','VL5HBl2B9Sg'],
['조폭 캔들','전날 캔들을 통째로 감싸는 대량 거래 양봉.','83XUhcB5eBw'],
['핵탄두','상한가 → 큰 음봉 → 다시 상한가. 음봉 때 던진 물량을 다 받아서 올린 거라 세력이 확실한 패턴.','ikcEuJbBJoU'],
['고수 패턴','위꼬리 음봉 다음날 갭 띄우고 밀렸는데 거래량이 오히려 줄어든 것. 물량이 안 나왔다는 뜻이라 다음 5일선 터치가 매수 자리.','9RWdo2lgEPM']]},
{g:'급등주 타법',ch:'초절정매집차트',items:[
['5일선 급등주','5일선이 45~60도로 가파르게 오르는 종목. 5일선 가격에 지정가로 사고, 종가가 5일선 밑이면 그날 종가에 정리 (장중 이탈은 무시).','DikOJzgf9qY'],
['10일선 급등주','상승 각도가 완만하거나 첫 지지가 10일선인 종목. 10일선 근처에서 사고, 종가가 10일선 밑이면 다음날 아침 매도.','uPhb1wZYJQg'],
['10일선 타법 (대장주)','대장주는 10일선에서 잡는다. 이격이 크게 벌어지면 50% 팔고 5·10일선에서 다시 사요.','TCYErJ1R_-k'],
['밀고 가기','급등 시 50%(당일 +18~20%면 70%) 팔고 나머지는 이평선 기준으로 들고 가요. 2~5%만 먹고 팔기를 반복하지 마라.','83XUhcB5eBw'],
['양봉타법 / 334','시간외에서 관리된 종목이 다음날 시가 +4~8%면 시가 30% → -3~4%에서 30% → 돌파 시 40%로 나눠 사요. +12% 넘게 시작하면 패스.','frSkZwuCD1c'],
['음봉타법','테마가 같이 빠질 때 주포가 살아 있으면 5일선·10일선 부근 지정가나 장 초반 음봉에서 사요.','frSkZwuCD1c'],
['물타기','2~4% 조금 빠질 때 조금씩 물타기는 금지. 크게 빠질 때(예 -20%) 크게 해야 단가가 내려가요.','uPhb1wZYJQg']]},
{g:'시간외 단일가',ch:'초절정매집차트',items:[
['시간외 상한가','다음날 하락 확률 "99%". 다만 다음날 시가가 +6~8%면 매수 가능, +13~15%면 금지.','-zFSYliTfro'],
['좋은 시간외','10분마다 3천~9천 주씩 일정하게 체결되다가 18시 동시호가에 큰 수량. 또는 빠질수록 거래량이 줄어드는 모습.','0YEUQcqzICg'],
['나쁜 시간외','17시까지 상한가였다가 +6%대로 밀림. 장중 뉴스엔 반응 없다가 시간외에서만 오름. 시간외 거래량 폭발은 "내일 음봉".','rcjYU5UD7vM'],
['주포 살아있음','호가에 1천~2천 주씩 걸어두고 바로 위 호가는 비워두는 등 주포가 종가와 호가를 관리하는 상태.','g1gs9v5O3Cc'],
['새벽 루틴','새벽 뉴스 → 시간외 체크 → 8:30~8:50 장전 동시호가에서 물량 빼는지 확인.','0YEUQcqzICg'],
['분봉 쪼개기','30분봉으로 매집 구간을 찾고, 3분·1분봉으로 매수 막대를 확인해요.','g7JrPh2bT10']]},
{g:'매도·손절',ch:'초절정매집차트',items:[
['목표가','매집 평균가(또는 바닥 최저가)의 2배. 잘 된 매집은 3~4배.','qR_5P3kG38A'],
['매집 평균가','30분봉 대량 거래 구간의 위쪽 1/3 지점, 또는 최대 거래량이 터진 가격대.','g7JrPh2bT10'],
['진폭파동','240일선과 최저점의 간격만큼 240일선 위로 올라가요. 1차 목표 = 240일선 + (240일선 - 최저가). 240일선이 무너지면 청산.','5AOpHID-p6w'],
['20일선 되돌림 파동','20일선이 저항이 돼서 반등마다 막히며 계단식으로 내려가는 것. 이러면 손절하고 강한 종목으로 갈아타요.','5AOpHID-p6w'],
['장대음봉','고점에서 몸통이 긴 음봉이 나오면 즉시 매도.','9o02mC-MQe4'],
['양아치 캔들','고점에서 전날 양봉을 음봉이 완전히 감싸는 것 (하락 장악형). 즉시 매도.','9o02mC-MQe4'],
['똥침','고점에서 상한가·갭 뒤 위꼬리가 길게 밀린 캔들. 즉시 매도. 단, 매집 구간 똥침은 다음날 종가를 올리면 괜찮아요.','9o02mC-MQe4'],
['음봉 2개','5일선 타법 종목이 5일선 위에서 음봉 2개가 나오면 무조건 매도.','9o02mC-MQe4'],
['쌍봉 · 3봉','고점이 2~3번 비슷하게 나오면 세력이 빠져나가는 자리. 진짜 세력은 쌍봉을 만들고 나가요.','uPhb1wZYJQg'],
['240일선 충돌','후발주나 매집 없는 종목이 240일선에 닿으면 매도.','TCYErJ1R_-k'],
['점상 풀림','상한가가 여러 번(예 5번) 풀리면 다음 풀림에 무조건 정리.','-zFSYliTfro'],
['손절 %','영상에는 고정 % 손절이 없어요. 전부 이평선과 캔들 기준이에요.','']]},
{g:'주마카세 핵심',ch:'주마카세',items:[
['양음양음','5일선 타면서 양봉·음봉이 번갈아 나오면 양봉에서 들어온 거래를 음봉에서 소화하며 한 단계씩 가격을 높이는 중. 다음 봉에서 반드시 힘을 보여줘야 해요(결전의 날).','1KmKRYnu0Fo'],
['당일 매수 자리','5일선 살짝 이탈하는 척하다 바로 회복할 때, 밑꼬리 달고 양전할 때. 분봉은 오른쪽 바닥이 더 높은 쌍바닥이 좋아요.','1KmKRYnu0Fo'],
['벽돌 쌓기','갭을 예쁘게 메워주며 빈 공간 없이 쌓아야 다음 벽돌도 쌓을 수 있어요. 5일선 터치 후 거래 터지며 급등.','1KmKRYnu0Fo'],
['앞 거래 구간 소화','앞에서 거래 터졌던 구간을 더 작은 거래로 소화하면 그 거래들이 매집으로 작용했을 수 있어요.','1KmKRYnu0Fo'],
['20일선 세 번째 도전','두 번 막혀도 저점 지키고 5일선 타며 이평선이 수렴하면 세 번째가 결전. 돌파하면 탄력, 실패하고 흐르면 관심 제외.','1KmKRYnu0Fo'],
['키 맞추기·순환매','많이 오른 대형주가 쉴 때 덜 오른 종목·테마로 수급이 분산돼요. 재료 좋고 트렌드 맞는데 그동안 안 오른 종목은 한번 움직이면 탄력이 강해요.','1KmKRYnu0Fo'],
['유동주식 대비 거래','거래가 많아 보여도 유동주식수 대비 작으면 아직 몸풀기. 더 시원하게 터지는지 봐요.','1KmKRYnu0Fo'],
['대표주가 테마를 연다','대형 대표주(예: 바이오 대표)가 바닥권 거래와 함께 움직이면 테마 전체로 수급이 돌 수 있는 신호. 중소형으로 확산되는지 확인.','1KmKRYnu0Fo'],
['전저점 지키고 5일선 턴','지수 하락에도 전저점을 안 깨고, 5일선을 턴시키며 캔들이 이평선 위로 올라타면 지수보다 강한 종목. 이걸 확인하고 관점을 잡아요.','o1bGyFveaMQ'],
['갭 뜬 뒤 5분선 조정','20% 이상 갭 출발 후 살짝 조정, 분봉 5분선 조정 받고 바로 상한가까지 가는 패턴이 자주 나와요.','o1bGyFveaMQ'],
['작은 거래로 매물대 돌파','앞 거래보다 작은 거래로 매물대를 이겨내고 상한가를 하루 종일 지키면 다음날도 추가 상승 기대.','o1bGyFveaMQ'],
['상한가 다음날 의지 확인','상한가 다음날 위에서 놀며 지지 후 거래 붙으면 바로 상승 의지, 밑으로 흐르며 음전하면 의지 없음. 살짝 빠졌다 바로 회복은 괜찮아요.','o1bGyFveaMQ'],
['반드시 떠야 할 자리','상한가 후 며칠 고점 높이며 5일선 타면 "이제 진짜 거래 터지며 떠야 할 타이밍". 못 뜨고 추세 이탈하면 5일선 이탈 시 미련 없이 버려요.','o1bGyFveaMQ'],
['거래 적은 종목 거르기','하루 거래 몇만 주, 거래대금 부족한 종목은 차트가 예뻐도 지지·저항 무시하고 제멋대로 움직여요. 테마에 돈이 들어오고 충분한 거래가 붙는 종목만.','o1bGyFveaMQ'],
['신규 상장주','가격 데이터가 부족해 한번 가면 많이 가지만, 빠지면 끝없이 빠져요. 예상과 다르면 바로 대응.','o1bGyFveaMQ'],
['털기 확인','바닥에서 머물다 직전 음봉 고점을 돌파하면 그 아래 구간이 트리거·털기였던 게 확인돼요.','o1bGyFveaMQ'],
['상한가 모아두기','상한가 종목은 매일 모아두고(상한가 법칙), 상한가 들어갔다 이탈한 종목도 따로(준상한가 법칙). 거래 너무 없거나 시총 너무 작으면 지워요.','X36Hi0jr6vs'],
['상한가 후 거래 급감','급락장에도 상한가를 끝까지 지킨 종목이 다음날 거래 급감하며 주가를 지키면 조정. 다시 거래 급증하면 2차 상승.','X36Hi0jr6vs'],
['음봉 3일 소화 양봉','여러 날 음봉을 단 하루 강한 양봉으로 소화하면 응축된 힘이 터진 트리거. 그 양봉 절반 이상을 힘없이 반납하지 않으면 상방 열어둬요.','X36Hi0jr6vs'],
['매물 공백','짧은 기간 급하게 빠지면 위에 매물이 충분히 안 쌓여서, 반등이 시작되면 생각보다 빠르고 강하게 올라와요.','X36Hi0jr6vs'],
['관심종목 정리 이유','내일 오를 종목 맞히려는 게 아니라, 장중에 아무 종목이나 뇌동매매하지 않고 미리 만든 시나리오 안에서 움직이려고. 조건 안 맞으면 안 하는 것도 대응.','X36Hi0jr6vs'],
['하락 막는 양봉','이평선 이탈 음봉 다음날 그 음봉 몸통을 소화하는 양봉이 나오면 하락을 막은 것. 다시 흘러내리면 의미 없음.','X36Hi0jr6vs'],
['60·120일선 돌파 후 지지','저점 진입을 못 했다면 급등 때 따라가지 말고, 눌림에서 돌파한 가격대(60·120일선)가 지지대로 바뀌는지 확인 후 노려요.','LtZv7ygWMCU'],
['고점 긴 윗꼬리 반복','고점에서 올렸다 뺐다 하며 긴 윗꼬리가 반복되면 물량 터는 중. 매도 신호예요. 그 뒤엔 개미만 남아 질질 흘러요.','LtZv7ygWMCU'],
['기대감 vs 재료 소멸','주가는 뉴스 확정 전 기대감 단계에서 먼저 움직여요. 일정(회동·발표) 당일 구체적 결과가 없으면 재료 소멸로 빠질 수 있어요. 시나리오 3개(구체적 결과 / 좋은 말만 / 사전 차트 훼손)를 미리 준비.','LtZv7ygWMCU'],
['진입 자리별 전략','저점에서 잡은 사람은 추세 따라 끌고 가고, 높은 자리 신규 진입자는 더 빠르게 대응. 어디서 샀느냐에 따라 시나리오가 달라요.','LtZv7ygWMCU'],
['5일선 타는 종목','5일선 타는 종목은 급등 아니면 급락. 5일선에 붙으면 사고, 5일선에서 멀어지면 팔아요.','IFTI_ucMPis'],
['저점 높이는 박스권','박스권에서 거래가 붙으며 저점을 계속 높이면 이평선이 자연스럽게 수렴해요. 지지 후 상승턴 + 거래 조금씩 증가 = 관심 시작.','IFTI_ucMPis'],
['저항이 지지로','어제 저항이던 60일선을 오늘 지지하고 올라오면 강한 자리예요.','IFTI_ucMPis'],
['욕심 버리기','시총 큰 종목이 상한가급 다음날 또 +20%면 2연상을 기대하기보다 고점 대량 거래·매물대에서 챙겨요. 분봉 이평선 밑으로 캔들이 들어가면 최소 분할 매도.','IFTI_ucMPis'],
['테마 대장 하락 전환','같이 움직인 종목 중 대장이 꺾이면 덩달이는 더 많이 빠져요. 내 종목 하나만 보지 말고 같은 테마를 같이 보세요.','IFTI_ucMPis'],
['바닥 첫 급등 후 조용한 조정','충분히 빠진 종목에 없던 거래가 들어오며 첫 급등(+20%) → 조정에서 거래량 크게 줄이고 저점 안 낮추고 이평선 이격 해소 → 거래만 오면 뜰 자리.','pk4EBxyT3so'],
['조정 중 거래량','하락하며 거래가 계속 터지면 고점 물량 이탈 의심. 거래 줄이며 주가 유지하면 다시 볼 수 있어요.','pk4EBxyT3so'],
['보합·하락 법칙','강상 다음날은 갭 뜨고 시작하는 게 정상인데, 갭이 작거나 마이너스 출발이면 분봉 지지 확인 후 한 번 더 볼 만해요.','pk4EBxyT3so'],
['좋은 자리 없으면 쉬기','관심종목이 많다고 다 매매할 필요 없어요. 좋은 자리가 안 나오면 넘어가는 것도 좋은 대응.','pk4EBxyT3so'],
['강했던 대장주의 반등','연속 상한가 대장주는 한 번에 다 팔 수 없어서, 충분히 빠진 뒤 지지하면 최소 한 번은 강한 반등을 줘요. 아무 급락주가 아니라 테마 중심·대장·거래 활발·재료 살아 있는 종목만.','fwBV_2p1V3c'],
['20일선 이탈 후 재지지','다들 20일선 기준으로 손절하니까, 20일선을 한 번 이탈했다가 다시 지지하는 게 오히려 더 좋아요(털고 가기).','fwBV_2p1V3c'],
['급등 말고 쉬는 자리','변동성 큰 장에선 급등주를 따라가지 말고 강했던 종목이 쉬어가는 자리를 기다려요. 엘리베이터도 중간에 멈춰요.','fwBV_2p1V3c'],
['음봉→양봉 막기→넘어서기','지수 급락일 음봉 → 다음날 양봉으로 막고 → 양봉이 음봉을 넘어서면 지수보다 강한 종목. 거래가 아직 안 터졌다면 자리만 만들어 놓은 상태, 거래 오면 급등.','MhUTDZ0W5Ds'],
['주봉으로 사이클 보기','1단 급락 후 횡보, 2단 급락 후 횡보가 나왔고 바닥에서 고점 때보다 더 큰 거래가 터지면 매집 흔적. 고점 넘기고 조정, 거래 줄며 돌파 = 준비 중.','MhUTDZ0W5Ds'],
['삼각산(에너지 저장소)','횡보 구간에서 나오는 대량 거래 양봉. 한 번보다 두 번, 세 번이면 더 좋아요. 앞에 삼각산이 있으면 상승이 더 강해요.','fhK8N8XC4OA'],
['적삼병 후 도지','3일 연속 양봉(적삼병) 뒤 거래 급감 도지 = 하루 종일 가격 유지 = 주포 관리 중. 과열 식히고 5일선 갭 메움. 다음날 거래 터지면 급등, 안 터지면 하루 더 조정.','fhK8N8XC4OA'],
['털기 구간','상승 전에 지수 급락 등으로 마지막 털기(최저가 장대음봉)가 나온 종목이 더 강하게 올라요.','fhK8N8XC4OA'],
['재료는 차트가 준비되면 나온다','주포는 재료를 갖고 있다가 상승에 써요. 답은 차트에서 찾으세요.','fhK8N8XC4OA'],
['장대양봉 후 거래 급감 조정','계절 테마는 매집하며 올리는 테마라 급하게 올리고 내려요. 장대양봉 뒤 거래량 급감하며 조정 → 5일선 근처 지지 = 매수 신호.','ASsrg7Xk1C0'],
['갭상승의 위험','갭이 크게 뜨면 시가 지지 못 할 때 음봉 마감이 많아요. 갭을 메워주고 올라가는 게 더 안정적.','ASsrg7Xk1C0'],
['대장 교체','덩달이가 장 초반부터 대장 상승률을 뛰어넘어 상한가 가면 대장 교체. 과거 대장이 오늘도 대장은 아니에요. 경험은 후보를 압축하고, 차트는 오늘의 대장을 확인해요.','ASsrg7Xk1C0'],
['상승 1·2·3파와 매도','분봉 조정 뒤 다시 거래 붙으며 고점 넘기면 2파. 거래 안 붙고 고점 낮아지면 무조건 매도. 경사가 완만·평평해지고 캔들이 이평선 밑으로 들어가면 매도 대기.','ASsrg7Xk1C0'],
['장기선 저항 이틀 테스트','60·120일선 아래서 이틀 연속 돌파 시도하며 매물 확인 → 매물 안 나오면 테마 분위기 좋을 때 끌어올려요.','ASsrg7Xk1C0'],
['하락 출발 후 밑꼬리 양전','강한 종목이 하락 출발 → 지켜야 할 자리 지지 → 밑꼬리 달고 시가 회복 → 양전. 시장이 약할 때는 처음부터 빨간불인 종목보다 이런 종목이 더 좋은 기회를 줘요. 저점 깨면 손절, 안 깨면 홀딩.','vLfD50_sLU8'],
['대장·부대장·덩달이','같은 테마는 순서가 정해져 있어요(예: 사료주는 미래생명자원이 선두). 대장이 상한가를 잡아주면 부대장·후발주에서도 기회. 대장이 무너지면 덩달이는 훨씬 빠르게 밀려요.','vLfD50_sLU8'],
['헤지 테마','지정학 리스크 같은 재료가 우선인 테마(사료주 등). 차트를 무시하진 않지만, 미리 매집하기보다 올리면서·내리면서 매집하는 경우가 많아요.','vLfD50_sLU8'],
['연속 상한가와 확산','상한가 한 번은 개별 재료로 끝날 수 있지만, 2연속 상한가가 나오면 같은 테마 후속주까지 수급이 퍼져요.','vLfD50_sLU8'],
['120일선 세 번째 도전','역배열 종목이 120일선 저항을 두 번 받고 세 번째 도전하면 뚫든 막히든 결정이 나요. 뚫으면 급등(삼성공조 예시).','vLfD50_sLU8'],
['시장보다 강한 종목','많이 오른 종목을 뒤늦게 따라가는 게 아니라, 시장이 빠질 때도 지켜야 할 자리를 지키고 재료와 거래가 살아 있는 종목.','vLfD50_sLU8'],
['지수 바닥 전 전략','지수 바닥이 확인되기 전까지는 지수보다 강한 테마 종목에서 트레이딩 관점으로 수익을 확실히 챙겨요. 바닥은 만들어도 바로 스트레이트로 오르긴 어려워요.','vLfD50_sLU8'],
['손실은 짧게','들어가기 전에 리스크 관리 시나리오를 미리 정해두고 실행하면, 변동성 큰 장에서도 손실은 짧게 수익은 길게 가져갈 수 있어요.','vLfD50_sLU8'],
['저점 역망치','충분히 빠지고 바닥에서 횡보하던 종목에 거래량과 함께 나온 위꼬리 긴 캔들. 처음으로 강한 매수세가 들어온 흔적, "잠자던 주식이 깨어나는 신호". 매수 신호가 아니라 관심종목에 넣는 첫 신호예요.','X4yjAb7isXA'],
['역망치 4가지 조건','① 위치: 충분한 가격조정 + 기간조정(바닥 횡보). 고점이나 하락 중에 나온 건 제외 ② 거래량: 평소보다 확실한 대량 ③ 다음 캔들: 역망치 저점을 지키고 몸통 부근 유지, 고점 재돌파 ④ 시장보다 강함: 시장이 빠져도 저점을 지킴.','X4yjAb7isXA'],
['역망치 뒤 가장 좋은 흐름','역망치 저점을 지키면서 거래가 줄며 며칠 쉬어 갭을 메우고, 5일선·20일선 수렴 자리에서 밑꼬리 달고 더 큰 거래로 급등.','X4yjAb7isXA'],
['역망치 실패','대량 거래 후 다시 역망치 저점을 이탈하면 의미 없어요. 대량 거래 뒤에도 어느 정도 거래가 유지되는 게 좋아요.','X4yjAb7isXA'],
['종가치기','하루 종일 상한가를 잡다가 장 막판 순식간에 20% 이상 빠지는 경우, 그 급락 구간을 지켜주면 종가 매수 대상이 돼요.','X4yjAb7isXA'],
['대장 vs 덩달이','같은 테마에서도 대장주는 버티고, 덩달이는 테마가 힘을 못 쓰면 힘없이 빠져요 (미래생명자원 vs 고려산업).','X4yjAb7isXA'],
['저시총 종목','시총 200억대 종목은 차트 공부용. 끌고 갈 종목은 아니고, 단타 자리는 소액으로만.','X4yjAb7isXA'],
['판단 순서','시장 → 테마 → 종목 순서로 봐요. 시장이 버텨주거나 반등할 때 확률이 높고, 그 안에서 강한 테마, 그 안에서 시장보다 강한 종목을 찾아요.','eXzCkQch2Io'],
['테마의 힘','종목 하나만 오르는 것보다 테마로 같이 오르는 게 좋아요. 테마에서 상한가까지 나오면 금상첨화.','eXzCkQch2Io'],
['샛별형','충분히 빠진 바닥권에서 ① 큰 음봉(매도 우위) ② 단봉·도지(하락 방어, 양단봉이면 더 좋음) ③ 강한 양봉(음봉 몸통 절반 이상 회복). 고점에서 나온 비슷한 모양은 의미 없어요.','eXzCkQch2Io'],
['석별형','샛별형을 뒤집은 모양. 고점에서 나오면 매도 신호.','eXzCkQch2Io'],
['샛별형 매수법','① 둘째날 저점을 지켜주는 걸 보고 셋째날 미리 들어가기(경험 필요) ② 셋째날 양봉이 장대양봉이 아니면 완성 확인 후 지지·저항선 보고 판단. 거래까지 늘면 확률 ↑. 초보는 늦더라도 확인하고 들어가요.','eXzCkQch2Io'],
['샛별형 손절','하락을 막아준 둘째날 저점 이탈, 또는 밑꼬리 달고 양전해서 샀는데 다시 시가 이탈하며 음전할 때. 대응 후 다시 예상대로 가면 또 사면 돼요.','eXzCkQch2Io'],
['지수 반등 거래량','지수 반등에 충분한 거래량(직전 상승 때 거래량에 버금가는)이 안 실리면 반등했다 다시 밀려요. 그럴 땐 바닥에서 옆으로 더 횡보가 필요해요.','eXzCkQch2Io'],
['놀던 자리','과거에 조정받고 머물렀던 가격대(예 60일선)까지 다시 빠지면 손익비 측면에서 기회. 5일선·20일선이 수렴하는 자리에서 튀어 오르기도 해요.','eXzCkQch2Io'],
['트릭 음봉','이평선을 깨고 내려왔지만 거래 들어온 저점은 지키고, 다음날 그 음봉을 한 번에 소화하면 그 음봉은 속임수였다는 증거.','eXzCkQch2Io'],
['수익 챙기기','시간외에서 크게 오른 다음날 장 초반 급등형으로 오르면 일단 매도 후 대기. 지금 시장은 수익 기회를 줄 때 챙기는 게 좋아요.','eXzCkQch2Io'],
['시장보다 강한 종목','지수가 20일선 지지하고 반등하는 자리에서, 20일선 위에 있는 종목이 시장보다 강한 종목. 20일선 조정도 안 오고 5일선 위에서 바로 뜨는 종목은 더 강해요. 20일선 밑에서 저항받는 종목은 약한 종목.','GideZqItZ7k'],
['20일선 밑꼬리 지지','20일선에 밑꼬리를 정확히 달며 지지 시도 → 지지 성공 → 5일선에 올라타며 상승. 요즘 가장 많이 나오는 흐름.','GideZqItZ7k'],
['5일선 밑꼬리','장중 조정 받다가 5일선에 정확하게 밑꼬리 달고 상승턴. 아직 거래가 안 터졌으면 "준비된 차트".','GideZqItZ7k'],
['상승 조정 후 첫 대량 거래','20일선 지지 후 3거래일 상승 조정 → 5일선 밑꼬리 → 첫 대량 거래 급등. 2일 연속 상승이 나올 수 있는 자리.','GideZqItZ7k'],
['대응 시나리오','5일선 부근에서 샀으면 들고 가고, 거래 터지며 추가 상승하면 수익 실현. 당일 저점 이탈이나 20일선 이탈이면 리스크 관리 후, 가격 회복할 때 다시 봐요.','GideZqItZ7k'],
['종목과 사랑에 빠지지 마라','좋은 종목은 매일 나와요. 괜찮아 보인다고 무작정 들고 가지 말고, 특정 종목에 집착하지 마세요.','GideZqItZ7k'],
['거래 덜 터짐 = 추세 유지','아직 큰 거래가 안 터졌으면 추세가 살아 있다고 봐요. 단기 급등이 나왔으면 수익은 챙겨가면서.','GideZqItZ7k'],
['고점 윗꼬리','고점에서 윗꼬리 = 친절한 매도 신호. 그래도 20일선에서 다시 지지하고 올라타면 전고점 돌파 여부를 다시 봐요.','GideZqItZ7k'],
['갭 메우기','갭 상승 뒤 갭을 메우면서 5일선과의 이격을 줄이고 지지하면, 다시 거래 터지며 고점 돌파 기대.','GideZqItZ7k'],
['단기 급등 후 눌림','단기간 크게 오른(예 140%) 종목이 10일선 지지를 시도해도 반등으로만 봐요. 초보자는 무너지면 대응이 어려우니 기다리기.','GideZqItZ7k'],
['덩달이','대장주가 갈 때 같이 움직이는 종목. 대장이 많이 오르면 덩달이가 앞으로 치고 나오기도 해요. 덩달이 움직임으로 대장주를 판단할 수도 있어요.','GideZqItZ7k'],
['시장이 건드리는 쪽','대형·중형·소형주 구분에 집착하지 말고 시장이 건드리는 쪽을 봐요. 지금처럼 개별주가 강할 땐 동전주는 볼 필요 없어요.','GideZqItZ7k'],
['기본 패턴','기간·가격 조정 → 횡보 → 털기 → 거래 터지며 이평선 돌파(5일선이 20일선 골든크로스) → 20일선까지 눌림 → 음봉 지지, 양봉 지지 → 다시 대량 거래로 급등.','FN8fhlOqezs'],
['돌고래 패턴','상승 → 20일선 부근에서 숨 고르기 → 전고점 돌파하며 재상승.','FN8fhlOqezs'],
['겹치기 캔들','많이 오른 종목은 추격하지 말고, 눌림 뒤 겹치기 캔들이 나올 때만 단타로.','FN8fhlOqezs'],
['추세 판단','음봉 마감 2일 연속이면 꺾일 수 있어요. 다음날 5일선을 지지하며 올라서면 괜찮고, 다음 목표는 전고점 돌파.','FN8fhlOqezs'],
['제외','시총 작고 거래 적은 점상은 상한가 법칙에서 제외. 추격 금지.','FN8fhlOqezs']]}
];
let D=null,T='edu';
const won=n=>Math.round(n).toLocaleString('ko-KR');
const pct=x=>(x>=0?'+':'')+(x*100).toFixed(2)+'%';
const MAC={5:'#f5a623',10:'#00a86b',20:'#8e5cf7',60:'#6b7684',240:'#191f28',480:'#b0b8c1'};
const MAT={5:'#17803d',20:'#1b2f7a',60:'#e8b64c',112:'#3b82f6',224:'#f29a9a',448:'#191f28'};   // 사용자의 토스 일봉 차트 색
const MA5={5:'#17803d',20:'#1b2f7a',60:'#e8b64c'};   // 사용자의 토스 5분봉 차트 색
function candles(ch){if(!ch||!ch.d||!ch.d.length)return'';const MC=ch.pal?MAT:ch.unit?MA5:MAC;const d=ch.d,n=d.length,W=330,H=150,VH=34,G=6,P=H-VH-G;
 let hi=-1/0,lo=1/0;d.forEach(r=>{hi=Math.max(hi,r[2]);lo=Math.min(lo,r[3])});for(const k in ch.ma)ch.ma[k].forEach(v=>{if(v!=null){hi=Math.max(hi,v);lo=Math.min(lo,v)}});(ch.lines||[]).forEach(([v])=>{hi=Math.max(hi,v);lo=Math.min(lo,v)});
 const y=v=>4+(hi-v)/((hi-lo)||1)*(P-8),bw=W/n,vm=Math.max(...d.map(r=>r[5]))||1;let g='';
 d.forEach((r,i)=>{const[,o,h,l,c,v]=r,x=i*bw+bw/2,up=c>=o,col=up?'#f04452':'#3182f6',t=y(Math.max(o,c)),bh=Math.max(1,Math.abs(y(o)-y(c)));
  g+=`<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${y(h).toFixed(1)}" y2="${y(l).toFixed(1)}" stroke="${col}" stroke-width="1"/>`+
  `<rect x="${(x-bw*0.36).toFixed(1)}" y="${t.toFixed(1)}" width="${(bw*0.72).toFixed(1)}" height="${bh.toFixed(1)}" fill="${col}"/>`+
  `<rect x="${(x-bw*0.36).toFixed(1)}" y="${(H-v/vm*VH).toFixed(1)}" width="${(bw*0.72).toFixed(1)}" height="${(v/vm*VH).toFixed(1)}" fill="${col}" opacity=".45"/>`});
 for(const k in ch.ma){const pts=ch.ma[k].map((v,i)=>v==null?null:`${(i*bw+bw/2).toFixed(1)},${y(v).toFixed(1)}`).filter(Boolean).join(' ');if(pts)g+=`<polyline fill="none" stroke="${MC[k]||'#999'}" stroke-width="1.2" points="${pts}"/>`}
 (ch.lines||[]).forEach(([v,col])=>g+=`<line x1="0" x2="${W}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="${col}" stroke-width="1.2" stroke-dasharray="5 4"/>`);
 g+=`<line x1="0" x2="${W}" y1="${P+G/2}" y2="${P+G/2}" stroke="#e5e8eb"/>`;
 const lg=Object.keys(ch.ma).map(k=>`<span style="color:${MC[k]}">${k}${ch.unit||'일'}</span>`).join(' ');
 const mk=(ch.marks||[]).map(([i,v,t,d])=>`<i class="mk ${isNaN(t)?'buy':''}" style="left:${Math.min(95,Math.max(4,(i*bw+bw/2)/W*100)).toFixed(1)}%;top:calc(${(y(v)/H*100).toFixed(1)}% ${d==='up'?'- 12px':'+ 13px'})">${t}</i>`).join('');
 const sv=`<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${g}</svg>`;
 return`<div class="cht">${mk?`<div class="plt">${sv}${mk}</div>`:sv}<div class="lg">${lg}<span>거래량</span></div></div>`}
let CG='all',CG2='all';
function conChips(){let h=['all',...new Set(CONCEPTS.map(x=>x.ch))].map(g=>`<button class="chip ${CG===g?'on':''}" onclick="CG='${g}';CG2='all';render()">${g==='all'?'전체':g} ${g==='all'?'':CONCEPTS.filter(x=>x.ch===g).reduce((k,x)=>k+x.items.length,0)}</button>`).join('');
 if(CG!=='all'){h+='<div class="row2">'+[['all',CG+' 전체'],...CONCEPTS.filter(x=>x.ch===CG).map(x=>[x.g,x.g])].map(([g,l])=>`<button class="chip sm ${CG2===g?'on':''}" onclick="CG2='${g}';render()">${l}</button>`).join('')+'</div>'}return h}
function conView(){return CONCEPTS.filter(x=>(CG==='all'||x.ch===CG)&&(CG2==='all'||x.g===CG2)).map(x=>`<div class="sec">${x.g}<span>${x.ch}</span></div>`+x.items.map(([t,d,v])=>`<div class="card con"><div class="nm2">${t}</div><p>${d}</p>${v?`<a class="vl" href="https://youtu.be/${v}" target="_blank" rel="noopener">출처 영상 보기</a>`:''}</div>`).join('')).join('')}
let E=null,EM='learn',EC='초절정매집차트',EL=null,ES=1,QZ=null;
let PG={done:{},wrong:{}};try{PG=Object.assign(PG,JSON.parse(localStorage.getItem('sf_edu')||'{}'))}catch(e){}
const savePG=()=>{try{localStorage.setItem('sf_edu',JSON.stringify(PG))}catch(e){}};
const shuf=a=>{a=[...a];for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};
const ESC=t=>String(t??'').replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`);
const les=r=>E.find(x=>x.rule===r);
const top0=()=>scrollTo(0,0);
async function eduLoad(){try{const r=await fetch('/api/lessons');if(!r.ok)throw 0;E=await r.json()}catch(e){E=null;if(T==='edu')$el('main').innerHTML='<div class="empty">학습 자료를 못 불러왔어요.</div><button class="btn" onclick="eduRender()">다시 불러오기</button>';return}
 if(T==='edu')eduRender()}
function eduRender(){const m=$el('main'),c=$el('chips');
 $el('ttl').textContent='타법 학습';
 if(!E){$el('meta').textContent='학습 자료 불러오는 중…';c.innerHTML='';m.innerHTML='';eduLoad();return}
 $el('meta').textContent=`타법 ${E.length}개 중 ${E.filter(x=>PG.done[x.rule]).length}개 배움`;
 c.innerHTML=`<div class="seg" style="flex-basis:100%;margin:0"><button class="${EM==='learn'?'on':''}" onclick="EM='learn';EL=null;eduRender();top0()">배우기</button><button class="${EM==='quiz'?'on':''}" onclick="EM='quiz';eduRender();top0()">차트 퀴즈</button></div>`+
  (EM==='learn'&&!EL?['초절정매집차트','주마카세'].map(ch=>`<button class="chip ${EC===ch?'on':''}" onclick="EC='${ch}';eduRender()">${ch}</button>`).join(''):'');
 m.innerHTML=EM==='quiz'?quizView():EL?lessonView(les(EL)):listView()}
// 단계 표시가 붙는 차트. upto 번째 단계까지만 색칠한다.
function stepChart(ch,steps,upto){const n=ch.d.length,svg=candles(ch).replace('<div class="cht"><svg','<div class="cht"><div class="plot"><svg').replace('</svg>',`</svg>${steps.slice(0,upto).map(([a,b],i)=>`<div class="hl" style="left:${(n-a)/n*100}%;width:${(a-b+1)/n*100}%"><em>${i+1}</em></div>`).join('')}</div>`);return svg}
function listView(){const L=E.filter(x=>x.channel===EC),d=L.filter(x=>PG.done[x.rule]).length;
 return`<div class="sec">${EC}<span>${d} / ${L.length}</span></div><div class="bar"><div style="width:${d/L.length*100}%"></div></div>`+
 L.map(x=>`<button class="les" onclick="openLesson('${x.rule}')"><span><b>${x.name}</b><small>${x.core}</small></span>${PG.wrong[x.rule]?'<i class="bad">복습</i>':PG.done[x.rule]?'<i class="ok">배움</i>':''}</button>`).join('')}
function openLesson(r){EM='learn';EL=r;EC=les(r).channel;ES=1;eduRender();top0()}
function lessonView(x){const all=ES>=x.steps.length,L=E.filter(y=>y.channel===x.channel),nx=L[L.indexOf(x)+1];
 const now=D&&!D.mock?D.signals.filter(s=>(s.rules||[s.rule]).includes(x.rule)):[];
 return`<button class="back" onclick="EL=null;eduRender();top0()">‹ 타법 목록</button><div class="card"><div class="nm">${x.name}</div><p class="core">${x.core}</p>
${stepChart(x.chart,x.steps,ES)}<p class="note">모양이 잘 보이게 만든 연습용 차트예요.</p>
<ol class="steps">${x.steps.slice(0,ES).map(([, ,t],i)=>`<li><em>${i+1}</em><span>${t}</span></li>`).join('')}</ol>
${all?`<div class="scn"><div><b class="dn">손절</b>${x.stop}</div><div><b class="up">익절</b>${x.take}</div></div><div class="trap"><b>헷갈리지 마세요</b>${x.trap}</div>
<details><summary>유튜버 말투로 이 차트 설명 보기</summary><p class="story">${x.story}</p></details>
${now.length?`<div class="mh">지금 이 타법에 걸린 종목</div><div class="src">${now.map(s=>`<span class="tag">${ESC(s.stock)}</span>`).join('')}</div>`:''}
<div class="src">${x.sources.map((v,k)=>`<a href="https://youtu.be/${v}" target="_blank" rel="noopener">출처 영상 ${k+1}</a>`).join('')}</div>
<button class="btn pri" onclick="learned('${x.rule}',${nx?`'${nx.rule}'`:'null'})">${nx?'배웠어요, 다음 타법':'배웠어요, 목록으로'}</button><button class="btn" onclick="ES=1;eduRender();top0()">처음부터 다시 보기</button>`
:`<button class="btn pri" onclick="ES++;eduRender()">다음 단계 (${ES}/${x.steps.length})</button>`}</div>`}
function learned(r,nx){PG.done[r]=1;savePG();if(nx)openLesson(nx);else{EL=null;eduRender();top0()}}
// ---------- 퀴즈 ----------
const QN=5;      // 차트 수. 한 차트에 두 문제씩 묻는다
function startQuiz(kind){let pool=E;if(kind==='done')pool=E.filter(x=>PG.done[x.rule]);if(kind==='wrong')pool=E.filter(x=>PG.wrong[x.rule]);
 let qs=shuf(pool).slice(0,QN).map(x=>{const q=x.quiz[Math.floor(Math.random()*x.quiz.length)];return mkQ(x,q.chart,q.match)});
 // 실제 스캔에 걸린 종목이 있으면 최대 2개를 실전 차트로 바꾼다
 if(kind==='all'&&D&&!D.mock)shuf(D.signals.filter(s=>s.chart&&(s.rules||[s.rule]).some(les))).slice(0,2).forEach((s,i)=>{const rs=s.rules||[s.rule];if(i<qs.length)qs[i]=mkQ(les(rs.find(les)),s.chart,rs,s.stock)});
 QZ={qs:shuf(qs),i:0,st:0,ok:0,pick:null,miss:[]};eduRender();top0()}
// 이름 보기 넷: 정답, 같은 유튜버 둘, 다른 유튜버 하나
function nameOpts(name,ch,match){const o=shuf(E.filter(y=>!match.includes(y.rule))),near=o.filter(y=>y.channel===ch).slice(0,2),far=o.filter(y=>!near.includes(y)).slice(0,1);
 return shuf([{s:name,ok:1},...[...near,...far].map(y=>({s:y.name}))])}
const whenOpts=w=>shuf(w.map((s,i)=>({s,ok:!i})));
// 한 차트에서 먼저 어떤 자리인지, 그다음 언제 살지 묻는다
const mkQ=(x,chart,match,stock)=>({x,chart,stock,bad:false,opts:[nameOpts(x.name,x.channel,match),whenOpts(x.when)]});
function pick(k){if(QZ.pick!=null)return;QZ.pick=k;const q=QZ.qs[QZ.i],r=q.x.rule;if(q.opts[QZ.st][k].ok)QZ.ok++;else q.bad=true;
 if(q.bad){PG.wrong[r]=1;if(!QZ.miss.includes(r))QZ.miss.push(r)}else if(QZ.st)delete PG.wrong[r];savePG();eduRender()}
function nextQ(){QZ.pick=null;if(QZ.st)QZ.i++;QZ.st^=1;eduRender();top0()}
function quizView(){if(DQ)return drillView();if(RQ)return realView();const wr=E.filter(x=>PG.wrong[x.rule]),dn=E.filter(x=>PG.done[x.rule]);
 if(!QZ)return`<div class="card"><p class="q">실전 차트로 매매 연습</p><p class="core"><b>단타</b>: 가상 100만원으로 1·3·5분봉을 실시간으로 보며 사고팔거나, 지난 차트 퀴즈를 풀어요.<br><b>일반</b>(주마카세·초절정): 타법이 나왔던 날로 되감아 어떤 자리인지, 언제 살지, 손절과 대응을 풀어요.</p>
<button class="btn pri" onclick="openPaper()">단타 가상매매 (100만원)</button><button class="btn" onclick="startDrill()">단타 차트 퀴즈 (5문제)</button>${DE?`<p class="note">${DE}</p>`:''}<button class="btn pri" onclick="startReal()">일반 연습 (5종목)</button>${RE?`<p class="note">${RE}</p>`:''}</div><div class="card"><p class="q">차트 모양 맞히기</p><p class="core">차트마다 어떤 자리인지 맞히고, 이어서 언제 살지 골라요. 차트 ${QN}개에 ${QN*2}문제예요. 틀린 타법은 복습에 모아둘게요.</p>
<button class="btn" onclick="startQuiz('all')">전체 타법으로 시작</button>${dn.length>=3?`<button class="btn" onclick="startQuiz('done')">배운 타법만 (${dn.length}개)</button>`:''}${wr.length?`<button class="btn" onclick="startQuiz('wrong')">틀린 타법 복습 (${wr.length}개)</button>`:''}</div>`;
 const n=QZ.qs.length;
 if(QZ.i>=n)return`<div class="card"><p class="q">퀴즈 끝</p><div class="big">${QZ.ok} / ${n*2}</div>${QZ.miss.length?'<p class="core">틀린 타법을 눌러 다시 배워보세요.</p>':'<p class="core">전부 맞혔어요.</p>'}<button class="btn pri" onclick="QZ=null;eduRender();top0()">퀴즈 다시 고르기</button></div>`+
  QZ.miss.map(r=>{const x=les(r);return`<button class="les" onclick="openLesson('${r}')"><span><b>${x.name}</b><small>${x.core}</small></span><i class="bad">복습</i></button>`}).join('');
 const q=QZ.qs[QZ.i],st=QZ.st,o=q.opts[st],p=QZ.pick,done=p!=null,ok=done&&o[p].ok,S=q.x.steps,seen=st&&done?S.length:st||done?S.length-1:0;
 return`<button class="back" onclick="QZ=null;eduRender();top0()">‹ 그만하기</button><div class="bar" style="margin-top:0"><div style="width:${(QZ.i*2+st+done)/(n*2)*100}%"></div></div>
<div class="card"><p class="note" style="margin:0 0 4px">${QZ.i+1}번째 차트 · ${['어떤 자리','언제 살까'][st]}</p><p class="q">${st?`‘${q.x.name}’ 자리예요. 언제 사는 게 맞을까요?`:'이 차트는 어떤 자리일까요?'}</p>${seen&&!q.stock?stepChart(q.chart,S,seen):candles(q.chart)}<p class="note">${q.stock?(st||done?'실제 종목: '+ESC(q.stock):'오늘 스캔에 걸린 실제 차트'):'연습용 차트'}</p>
${o.map((y,k)=>`<button class="ans ${!done?'':y.ok?'good':k===p?'miss':''}" ${done?'disabled':''} onclick="pick(${k})">${y.s}</button>`).join('')}
${done?`<div id="res"><p class="res ${ok?'':'up'}">${ok?'맞았어요':'아쉬워요. 정답은 ‘'+o.find(y=>y.ok).s+'’'}</p><ol class="steps">${S.slice(0,seen).map(([, ,t],i)=>`<li>${q.stock?'':`<em>${i+1}</em>`}<span>${t}</span></li>`).join('')}</ol>${st?`<div class="scn"><div><b class="dn">손절</b>${q.x.stop}</div><div><b class="up">익절</b>${q.x.take}</div></div><div class="trap"><b>헷갈리지 마세요</b>${q.x.trap}</div>`:''}<button class="btn pri" onclick="nextQ()">${!st?'그럼 언제 살까요?':QZ.i+1<n?'다음 차트':'결과 보기'}</button></div>`:''}</div>`}
// ---------- 실전 연습: 어떤 자리 → 언제 살까 → 손절 → 대응 ----------
let RQ=null,RE='';
const ACT={cut:'손절 기준을 깼으니 정리한다',hold:'기준 안에서 움직이니 들고 간다',take:'크게 올랐으니 일부라도 판다'};
async function startReal(){RE='차트 불러오는 중…';eduRender();try{const r=await fetch('/api/cases');if(!r.ok)throw 0;const j=await r.json();
  if(!j.cases.length){RE='아직 준비된 차트가 없어요. 첫 스캔이 끝난 뒤 다시 눌러주세요.';return eduRender()}
  const cuts=[...new Set(Object.values(j.guide).map(g=>g[1]))],cutOpts=c=>shuf([{s:c.cut,ok:1},...shuf(cuts.filter(t=>t!==c.cut)).slice(0,2).map(s=>({s}))]);
  RQ={mock:j.mock,i:0,step:0,pick:null,ok:0,list:j.cases.map(c=>({...c,qs:[nameOpts(c.name,c.channel,c.match),whenOpts(c.when),cutOpts(c),Object.keys(ACT).map(a=>({s:ACT[a],ok:a===c.act}))]}))};RE=''}
 catch(e){RE='차트를 못 불러왔어요. 잠시 뒤 다시 눌러주세요.'}eduRender();top0()}
// 문제 시점까지만 자른 차트
function cutChart(c,show,lines){const n=c.chart.d.length-c.after+show,ma={};for(const k in c.chart.ma)ma[k]=c.chart.ma[k].slice(0,n);return candles({d:c.chart.d.slice(0,n),ma,lines})}
function pickReal(k){if(RQ.pick!=null)return;RQ.pick=k;if(RQ.list[RQ.i].qs[RQ.step][k].ok)RQ.ok++;eduRender()}
function nextReal(){RQ.pick=null;if(RQ.step<3)RQ.step++;else{RQ.step=0;RQ.i++}eduRender();top0()}
function realView(){const n=RQ.list.length;
 if(RQ.i>=n)return`<div class="card"><p class="q">실전 연습 끝</p><div class="big">${RQ.ok} / ${n*4}</div><p class="core">문제에 나온 결과는 요즘 거래가 많은 종목에서 뽑은 거라, 타법의 실제 승률은 아니에요.</p><button class="btn pri" onclick="RQ=null;startReal()">새 종목으로 한 번 더</button><button class="btn" onclick="RQ=null;eduRender();top0()">끝내기</button></div>`;
 const c=RQ.list[RQ.i],st=RQ.step,p=RQ.pick,done=p!=null,q=c.qs[st],ok=done&&q[p].ok,buyL=[c.close,'#191f28'],stopL=[c.stop,'#3182f6'],takeL=[c.take,'#f04452'];
 const show=st<3?0:done?c.after:c.day,lines=st<2?[]:st===2?(done?[buyL,stopL]:[buyL]):[buyL,stopL,takeL];
 const T=['이 차트는 어떤 자리일까요?',`‘${c.name}’ 자리예요. 언제 사는 게 맞을까요?`,`${won(c.close)}원에 샀어요. 언제 손절해야 할까요?`,`산 지 ${c.day}일째예요. 어떻게 할까요?`][st];
 const last=c.chart.d[c.chart.d.length-c.after+c.day-1];
 const why=[`${c.channel}의 ‘${c.name}’ 자리예요.`,`${c.channel} 방식의 매수 타점은 ‘${c.buy}’예요. 이날 종가 ${won(c.close)}원이 그 자리였어요.`,
  `이 타법은 ‘${c.cut}’예요. 이 차트에서는 ${won(c.stop)}원이고, 산 가격에서 ${pct(c.stop/c.close-1)}예요.`,
  {cut:`${c.day}일째 종가 ${won(last[4])}원이 손절 기준 ${won(c.stop)}원 아래예요. 기다리지 않고 정리하는 자리예요.`,hold:`종가가 손절 기준 ${won(c.stop)}원 위에 있고, 익절선 ${won(c.take)}원에도 아직 안 닿았어요.`,take:`${c.day}일째 고가 ${won(last[2])}원이 익절선 ${won(c.take)}원에 닿았어요. 일부 챙기고 나머지는 기준대로 끌고 가요.`}[c.act]][st];
 return`<button class="back" onclick="RQ=null;eduRender();top0()">‹ 그만하기</button><div class="bar" style="margin-top:0"><div style="width:${(RQ.i*4+st+done)/(n*4)*100}%"></div></div>
<div class="card"><p class="note" style="margin:0 0 4px">${RQ.i+1}번째 종목 · ${['어떤 자리','언제 살까','손절 기준','대응'][st]}</p><p class="q">${T}</p>${cutChart(c,show,lines)}
${lines.length?`<p class="note">점선: 검정 매수${lines.length>1?', 파랑 손절':''}${lines.length>2?', 빨강 익절':''}</p>`:''}
${q.map((o,k)=>`<button class="ans ${!done?'':o.ok?'good':k===p?'miss':''}" ${done?'disabled':''} onclick="pickReal(${k})">${o.s}</button>`).join('')}
${done?`<p class="res ${ok?'':'up'}">${ok?'맞았어요':'아쉬워요'}</p><p class="story" style="margin-top:8px">${why}</p>${st===3?`<div class="trap" style="background:#e8f3ff;color:#1b3a6b"><b style="color:#1b64da">${RQ.mock?'연습용 가짜 종목':'실제 결과'}</b>${ESC(c.stock)} · ${c.date} · ${c.after}일 뒤 ${pct(c.ret)}</div>`:''}<button class="btn pri" onclick="nextReal()">${!st?'그럼 언제 살까요?':st<3?'다음':RQ.i+1<n?'다음 종목':'결과 보기'}</button>`:''}</div>`}
function render(){$el('ttl').textContent=T==='con'?'개념 정리':'타법 학습';if(T==='edu')return eduRender();$el('meta').textContent=`개념 ${CONCEPTS.reduce((n,x)=>n+x.items.length,0)}개`;$el('chips').innerHTML=conChips();$el('main').innerHTML=conView()}
// 바깥 화면에서 부르는 문
// ---------- 단타 자리 연습 ----------
let DQ=null,DE='';
const DA={break:'돌파 매수',pull:'눌림 매수',skip:'안 산다'};
async function startDrill(){DE='차트 불러오는 중…';eduRender();try{const r=await fetch('/api/drill',{cache:'no-store'});if(!r.ok)throw 0;const j=await r.json();
  if(!j.cases.length){DE='아직 문제로 낼 5분봉이 없어요. 장중 감시가 한 번 돈 뒤에 다시 눌러주세요.';return eduRender()}
  DE='';DQ={c:j.cases,i:0,ok:0,pick:null,mock:j.mock}}catch(e){DE='못 불러왔어요. 다시 눌러주세요.'}eduRender();top0()}
function drillPick(k){if(DQ.pick)return;DQ.pick=k;if(k===DQ.c[DQ.i].answer)DQ.ok++;eduRender()}
function drillView(){const n=DQ.c.length,w=v=>Math.round(v).toLocaleString('ko-KR'),pc=x=>(x>=0?'+':'')+(x*100).toFixed(1)+'%';
 if(DQ.i>=n)return`<div class="card"><p class="q">연습 끝</p><div class="big">${DQ.ok} / ${n}</div><p class="core">정답은 조건 규칙의 판단이에요. 규칙대로 골라도 손절이 날 수 있어요.</p><button class="btn pri" onclick="DQ=null;startDrill()">새 문제 풀기</button><button class="btn" onclick="DQ=null;eduRender();top0()">끝내기</button></div>`;
 const q=DQ.c[DQ.i],p=DQ.pick,ok=p===q.answer;
 const res=q.end==='target'?'1차 익절가에 먼저 닿았어요':q.end==='stop'?'손절선에 먼저 닿았어요':q.end==='open'?'1시간 안에 익절도 손절도 안 닿았어요':'그 뒤 1시간';
 return`<button class="back" onclick="DQ=null;eduRender();top0()">‹ 그만하기</button><div class="card"><p class="q">마지막 봉에서 어떻게 할까요?</p>${candles(p?q.after:q.question)}<p class="note">${DQ.i+1} / ${n}${DQ.mock?' · 연습용 가짜 데이터':''}${p?` · ${ESC(q.stock)} ${q.day}`:''}</p>
${Object.entries(DA).map(([k,t])=>`<button class="ans ${!p?'':k===q.answer?'good':k===p?'miss':''}" ${p?'disabled':''} onclick="drillPick('${k}')">${t}</button>`).join('')}
${p?`<p class="res ${ok?'':'up'}">${ok?'맞았어요':'아쉬워요. 규칙상 정답은 ‘'+DA[q.answer]+'’'}</p><ul>${q.why.map(x=>`<li>${x}</li>`).join('')}</ul>${q.plan?`<p class="story">매수 ${w(q.plan.entry)}원 · 손절 ${w(q.plan.stop)}원 · 1차 익절 ${w(q.plan.t1)}원</p>`:''}<p class="story">${res}. 이후 최고 ${pc(q.high)}, 최저 ${pc(q.low)}</p><button class="btn pri" onclick="DQ.i++;DQ.pick=null;eduRender();top0()">${DQ.i+1<n?'다음 문제':'결과 보기'}</button>`:''}</div>`}
window.Study={
 count:()=>({learned:Object.keys(PG.done).length,concepts:CONCEPTS.reduce((n,x)=>n+x.items.length,0)}),
 open(host,tab,title){onStudyTitle=title;if(!ROOT){ROOT=host.attachShadow({mode:'open'});ROOT.innerHTML=`<style>${STUDY_CSS}</style><div class="study"><div class="meta" id="meta"></div><div class="chips" id="chips"></div><main id="main"></main></div>`}
  if(T!==tab){T=tab;EL=null}
  if(!D)fetch('/api/signals').then(r=>r.ok?r.json():null).then(j=>{D=j}).catch(()=>{});render()}
};
