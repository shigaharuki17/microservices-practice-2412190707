#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/.."
BASE="http://127.0.0.1:${GATEWAY_PORT:-18081}"
DEMO_TMP=$(mktemp -d /tmp/repair-demo.XXXXXX)
chmod 700 "$DEMO_TMP"
cleanup() { find "$DEMO_TMP" -maxdepth 1 -type f -delete; rmdir "$DEMO_TMP"; }
on_exit() {
  local rc=$?
  if test "$rc" -ne 0; then
    echo "流程中断：标记=${MARKER:-尚未生成}，住户ID=${RID:-未获取}，人员ID=${TID:-未获取}，工单ID=${OID:-未获取}。先按标记查询核对，勿盲目重发写请求。" >&2
  fi
  cleanup
}
trap on_exit EXIT
# 只读取本地测试账号密码，直接经管道送给 curl，不在终端打印。
python3 - <<'PYLOGIN' | curl --noproxy '*' -sS --fail-with-body --max-time 15 \
  -H 'Content-Type: application/json' --data-binary @- \
  "$BASE/api/auth/login" > "$DEMO_TMP/login.json"
import json
from pathlib import Path
env={}
for line in Path('.env').read_text().splitlines():
    if line.strip() and not line.lstrip().startswith('#') and '=' in line:
        key,value=line.split('=',1);env[key.strip()]=value.strip().strip('"').strip("'")
assert env.get('DEMO_ADMIN_PASSWORD'), '本地 .env 缺少管理员演示密码'
print(json.dumps({'username':'admin','password':env['DEMO_ADMIN_PASSWORD']}))
PYLOGIN
python3 - "$DEMO_TMP" <<'PYTOKEN'
import json,sys
from pathlib import Path
p=Path(sys.argv[1]);data=json.loads((p/'login.json').read_text())
assert data['role']=='ADMIN'
(p/'auth.header').write_text('Authorization: Bearer '+data['accessToken']+'\n')
(p/'auth.header').chmod(0o600)
(p/'login.json').unlink()
print('管理员登录成功；密码和 Token 不显示。')
PYTOKEN
api() {
  local method=$1 path=$2
  shift 2
  curl --noproxy '*' --silent --show-error --fail-with-body \
    --connect-timeout 3 --max-time 15 -X "$method" \
    -H "@$DEMO_TMP/auth.header" -H 'Content-Type: application/json' \
    "$BASE$path" "$@"
}
json_id() { python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])'; }
check_state() {
  python3 -c 'import json,sys;d=json.load(sys.stdin);assert d["status"]==sys.argv[1],d;print("工单 #"+str(d["id"])+" → "+d["status"])' "$1"
}
# 重启后先等查询路由就绪；这里只重试 GET，不自动重放写操作。
READY=no
for i in $(seq 1 60); do
  if api GET /api/repair-orders > /dev/null 2>&1 && \
     api GET /api/portal/residents > /dev/null 2>&1 && \
     api GET /api/portal/technicians > /dev/null 2>&1; then READY=yes;break;fi
  sleep 2
done
test "$READY" = yes || { echo '业务路由未就绪，请查看日志。';exit 1; }
MARKER=TERM-$(date +%s)-$RANDOM
PHONE=19$(date +%s%N | tail -c 10)
echo "本次演示标记=$MARKER（写请求前记录，失败时据此核对）"
# 1. 新增住户；只捕获本次响应中的 ID，不假设 ID=1。
api POST /api/portal/residents \
  --data-binary "{\"name\":\"$MARKER\",\"phone\":\"$PHONE\"}" > "$DEMO_TMP/resident.json"
RID=$(json_id < "$DEMO_TMP/resident.json")
echo "已创建住户 ID=$RID"
# 2. 新增匹配水管技能、可以接单的维修人员。
api POST /api/portal/technicians \
  --data-binary "{\"name\":\"$MARKER\",\"phone\":\"18${PHONE:2}\",\"skill\":\"PLUMBING\",\"available\":true}" > "$DEMO_TMP/technician.json"
TID=$(json_id < "$DEMO_TMP/technician.json")
echo "已创建维修人员 ID=$TID"
# 3. 创建报修。
api POST /api/repair-orders \
  --data-binary "{\"residentId\":$RID,\"location\":\"终端演示厨房\",\"description\":\"$MARKER 水管漏水\",\"category\":\"PLUMBING\"}" > "$DEMO_TMP/order.json"
OID=$(json_id < "$DEMO_TMP/order.json")
check_state SUBMITTED < "$DEMO_TMP/order.json"
echo "演示标记=$MARKER 住户ID=$RID 维修人员ID=$TID 工单ID=$OID"
# 4. 审核通过。
api POST /api/repair-orders/$OID/review --data-binary '{"approved":true,"note":"情况属实，同意维修"}' | check_state APPROVED
# 5. 派单。
api POST /api/repair-orders/$OID/assign --data-binary "{\"technicianId\":$TID}" | check_state ASSIGNED
# 6. 确认接单，进入维修中。
api POST /api/repair-orders/$OID/accept --data-binary "{\"technicianId\":$TID}" | check_state ACCEPTED
# 7. 提交完工。
api POST /api/repair-orders/$OID/complete --data-binary '{"note":"更换接头，完成初次维修"}' | check_state COMPLETED
# 8. 演示一次验收不通过，退回返修。
api POST /api/repair-orders/$OID/acceptance --data-binary '{"approved":false,"note":"仍有少量渗漏，请重新密封"}' | check_state ACCEPTED
# 9. 再次完工。
api POST /api/repair-orders/$OID/complete --data-binary '{"note":"重新密封并测试，无渗漏"}' | check_state COMPLETED
# 10. 验收通过，关闭工单。
api POST /api/repair-orders/$OID/acceptance --data-binary '{"approved":true,"note":"现场检查无渗漏，验收通过"}' | check_state CLOSED
# 11. 再查同一工单，确认状态已持久化。
api GET /api/repair-orders/$OID | check_state CLOSED
# 12. 查看操作记录；本次应有8条，均为管理员操作。
api GET /api/repair-orders/$OID/history | python3 -c 'import json,sys;rows=json.load(sys.stdin);assert len(rows)==8;print("处理记录：");[print(r["action"],r["actor"],r["note"]) for r in rows]'
# 13. 查询本工单的异步通知。允许消息稍后到达，最多查询15次，每次查询后间隔2秒；网络等待另计。
NOTIFIED=no
for i in $(seq 1 15); do
  if api GET /api/residents/notifications | python3 -c 'import json,sys;rows=json.load(sys.stdin);assert any(r["repairId"]==int(sys.argv[1]) for r in rows)' "$OID" 2>/dev/null; then NOTIFIED=yes;break;fi
  sleep 2
done
if test "$NOTIFIED" = yes;then
  echo '已找到本工单的异步通知。'
else
  echo '工单已关闭，但通知尚未在等待期限内出现，请检查 RabbitMQ 和消费日志。'
  exit 1
fi
echo "整套流程完成。演示记录保留在数据库中，工单 ID=$OID；没有执行支付。"
