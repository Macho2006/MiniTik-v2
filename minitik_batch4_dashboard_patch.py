from pathlib import Path
import shutil
from datetime import datetime

main_file = Path("main.py")
template_file = Path("templates/monetization.html")

if not main_file.exists() or not template_file.exists():
    raise SystemExit("STOP: Required project files not found.")

main = main_file.read_text()
dashboard_start = "@app.route('/monetization')"
dashboard_end = "# ===== COINS + WITHDRAW - DEMO MODE ====="
withdraw_start = "@app.route('/withdraw', methods=['GET', 'POST'])"
withdraw_end = "# ===== END MONETIZATION ROUTES ====="

if main.count(dashboard_start) != 1 or main.count(dashboard_end) != 1:
    raise SystemExit("STOP: Dashboard route markers are not unique.")

if main.count(withdraw_start) != 1 or main.count(withdraw_end) != 1:
    raise SystemExit("STOP: Withdrawal route markers are not unique.")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
shutil.copy2(main_file, f"main.py.backup_batch4_{stamp}")
shutil.copy2(template_file, f"templates/monetization.html.backup_batch4_{stamp}")

dashboard = '''@app.route('/monetization')
@verified_required
def monetization():
    conn = get_db()
    c = conn.cursor()
    month = datetime.now().strftime('%Y-%m')

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS lifetime_earnings,
               COALESCE(SUM(views), 0) AS eligible_views
        FROM creator_earnings WHERE username=%s
    """, (current_user.username,))
    lifetime = c.fetchone()
    lifetime_earnings = round(float(lifetime['lifetime_earnings'] or 0), 2)
    eligible_views = int(lifetime['eligible_views'] or 0)

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS earnings
        FROM creator_earnings
        WHERE username=%s AND month=%s
    """, (current_user.username, month))
    monthly = c.fetchone()
    total_earnings = round(float(monthly['earnings'] or 0), 2)

    c.execute("""
        SELECT
          COALESCE(SUM(CASE WHEN LOWER(status)='pending'
                            THEN amount_usd ELSE 0 END), 0) AS pending_total,
          COALESCE(SUM(CASE WHEN LOWER(status)='approved'
                            THEN amount_usd ELSE 0 END), 0) AS approved_total,
          COUNT(*) FILTER (WHERE LOWER(status)='pending') AS pending_count
        FROM withdrawals WHERE username=%s
    """, (current_user.username,))
    payout = c.fetchone()

    pending_withdrawals = round(float(payout['pending_total'] or 0), 2)
    approved_withdrawals = round(float(payout['approved_total'] or 0), 2)
    pending_count = int(payout['pending_count'] or 0)

    available_to_withdraw = round(max(
        0, lifetime_earnings - pending_withdrawals - approved_withdrawals
    ), 2)

    c.execute("SELECT balance FROM coins WHERE username=%s",
              (current_user.username,))
    coin_row = c.fetchone()
    balance = int(coin_row['balance'] or 0) if coin_row else 0

    c.execute("""
        SELECT * FROM withdrawals
        WHERE username=%s ORDER BY timestamp DESC LIMIT 10
    """, (current_user.username,))
    withdrawals = c.fetchall()

    conn.close()

    return render_template(
        'monetization.html',
        total_earnings=total_earnings,
        lifetime_earnings=lifetime_earnings,
        eligible_views=eligible_views,
        pending_withdrawals=pending_withdrawals,
        approved_withdrawals=approved_withdrawals,
        pending_count=pending_count,
        available_to_withdraw=available_to_withdraw,
        balance=balance,
        withdrawals=withdrawals
    )

'''

start = main.index(dashboard_start)
end = main.index(dashboard_end, start)
main = main[:start] + dashboard + main[end:]

withdrawal = '''@app.route('/withdraw', methods=['GET', 'POST'])
@verified_required
def withdraw():
    if request.method == 'GET':
        return redirect('/monetization')

    try:
        amount = float(request.form.get('amount', '').strip())
    except (TypeError, ValueError):
        flash('Enter a valid withdrawal amount.', 'error')
        return redirect('/monetization')

    method = (request.form.get('method') or '').strip().lower()
    bank = (request.form.get('bank') or '').strip()
    usdt = (request.form.get('usdt') or '').strip()

    if amount != amount or amount <= 0 or amount == float('inf'):
        flash('Enter a valid positive amount.', 'error')
        return redirect('/monetization')

    if amount < 10:
        flash('Minimum withdrawal is $10.', 'error')
        return redirect('/monetization')

    if method not in ('bank', 'usdt'):
        flash('Choose a valid withdrawal method.', 'error')
        return redirect('/monetization')

    if method == 'bank' and not bank:
        flash('Enter your bank details.', 'error')
        return redirect('/monetization')

    if method == 'usdt' and not usdt:
        flash('Enter your USDT wallet address.', 'error')
        return redirect('/monetization')

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT COALESCE(SUM(earnings), 0) AS earnings
        FROM creator_earnings WHERE username=%s
    """, (current_user.username,))
    earnings = float(c.fetchone()['earnings'] or 0)

    c.execute("""
        SELECT COALESCE(SUM(amount_usd), 0) AS reserved
        FROM withdrawals
        WHERE username=%s
        AND LOWER(status) IN ('pending', 'approved')
    """, (current_user.username,))
    reserved = float(c.fetchone()['reserved'] or 0)

    available = max(0, earnings - reserved)

    if amount > available:
        conn.close()
        flash(
            f'Insufficient creator earnings. Available: ${available:.2f}.',
            'error'
        )
        return redirect('/monetization')

    c.execute("""
        INSERT INTO withdrawals
        (username, amount_usd, method, bank_details,
         usdt_wallet, status, timestamp)
        VALUES (%s, %s, %s, %s, %s, 'pending', %s)
    """, (
        current_user.username,
        amount,
        method,
        bank if method == 'bank' else None,
        usdt if method == 'usdt' else None,
        time.time()
    ))

    conn.commit()
    conn.close()

    flash(
        'Withdrawal request submitted for manual review. '
        'This is not an instant payment.',
        'success'
    )
    return redirect('/monetization')

'''

start = main.index(withdraw_start)
end = main.index(withdraw_end, start)
main = main[:start] + withdrawal + main[end:]

template = '''{% extends "base.html" %}
{% block title %}Creator Monetization | MiniTik{% endblock %}
{% block content %}

<div style="padding:20px;max-width:760px;margin:auto;color:#fff">
    <h2 style="text-align:center">💰 Creator Monetization</h2>

    <div style="display:flex;gap:10px;margin:20px 0">
        <button onclick="showTab('earnings')" id="tab-earnings"
        style="flex:1;padding:11px;background:#fe2c55;border:0;border-radius:8px;color:white">
        Overview</button>

        <button onclick="showTab('wallet')" id="tab-wallet"
        style="flex:1;padding:11px;background:#222;border:0;border-radius:8px;color:white">
        Coin Wallet</button>

        <button onclick="showTab('withdraw')" id="tab-withdraw"
        style="flex:1;padding:11px;background:#222;border:0;border-radius:8px;color:white">
        Withdraw</button>
    </div>

    <div id="earnings-tab">
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px">

            <div class="creator-stat">
                <b>${{ '%.2f'|format(total_earnings) }}</b>
                <span>This Month</span>
            </div>

            <div class="creator-stat">
                <b>${{ '%.2f'|format(lifetime_earnings) }}</b>
                <span>Lifetime Earnings</span>
            </div>

            <div class="creator-stat">
                <b>{{ eligible_views }}</b>
                <span>Eligible Views</span>
            </div>

            <div class="creator-stat">
                <b>${{ '%.2f'|format(available_to_withdraw) }}</b>
                <span>Available to Request</span>
            </div>

            <div class="creator-stat">
                <b>${{ '%.2f'|format(pending_withdrawals) }}</b>
                <span>Pending ({{ pending_count }})</span>
            </div>

            <div class="creator-stat">
                <b>${{ '%.2f'|format(approved_withdrawals) }}</b>
                <span>Approved Withdrawals</span>
            </div>
        </div>

        <p style="text-align:center;color:#aaa;font-size:13px;margin-top:18px">
            Estimated rate: $0.05 per 1,000 eligible views.
            Earnings are estimates, not guaranteed payouts.
        </p>
    </div>

    <div id="wallet-tab" style="display:none">
        <div class="creator-stat" style="text-align:center">
            <b>{{ balance }} Coins</b>
            <span>Demo balance, separate from creator earnings</span>
        </div>

        <p style="text-align:center;color:orange">
            DEMO MODE: No real payment is processed.
        </p>

        <form method="POST" action="/buy_coins"
        style="display:grid;gap:10px">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
            <button name="coins" value="100">100 Coins - Demo</button>
            <button name="coins" value="500">500 Coins - Demo</button>
            <button name="coins" value="1000">1000 Coins - Demo</button>
        </form>
    </div>

    <div id="withdraw-tab" style="display:none">
        <div class="creator-stat" style="text-align:center">
            <b>${{ '%.2f'|format(available_to_withdraw) }}</b>
            <span>Available Creator Earnings</span>
        </div>

        <p style="color:#aaa;text-align:center;font-size:13px">
            Minimum request: $10. Requests are reviewed manually.
            Submission does not mean payment has been made.
        </p>

        <form method="POST" action="/withdraw" style="display:grid;gap:10px">
            <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">

            <input type="number" min="10"
            max="{{ '%.2f'|format(available_to_withdraw) }}"
            step="0.01" name="amount"
            placeholder="Amount in USD" required>

            <select name="method" id="withdraw-method"
            onchange="updateWithdrawalFields()" required>
                <option value="bank">Bank Transfer - Nigeria</option>
                <option value="usdt">USDT - TRC20</option>
            </select>

            <input type="text" name="bank" id="bank-details"
            placeholder="Bank Name | Account Number | Account Name">

            <input type="text" name="usdt" id="usdt-wallet"
            placeholder="USDT TRC20 Wallet Address" style="display:none">

            <button type="submit">Submit Withdrawal Request</button>
        </form>

        <h3 style="margin-top:24px">Withdrawal History</h3>

        {% for w in withdrawals %}
        <div style="background:#111;padding:12px;border-radius:8px;margin:7px 0">
            ${{ '%.2f'|format(w.amount_usd or 0) }}
            · {{ w.method|upper }}
            · {{ w.status|capitalize }}
        </div>
        {% else %}
        <p style="color:#888">No withdrawal requests yet.</p>
        {% endfor %}
    </div>
</div>

<style>
.creator-stat {
    background:#111;
    padding:18px;
    border-radius:12px;
    display:flex;
    flex-direction:column;
    gap:7px;
}
.creator-stat b {
    font-size:25px;
}
.creator-stat span {
    color:#999;
    font-size:13px;
}
#monetization-placeholder {
    display:none;
}
#monetization-content button,
form[action="/buy_coins"] button,
form[action="/withdraw"] button {
    padding:13px;
    background:#fe2c55;
    color:white;
    border:0;
    border-radius:8px;
}
input, select {
    box-sizing:border-box;
    width:100%;
    padding:12px;
    background:#222;
    color:white;
    border:1px solid #444;
    border-radius:8px;
}
</style>

<script>
function showTab(tab) {
    ['earnings', 'wallet', 'withdraw'].forEach(function(name) {
        document.getElementById(name + '-tab').style.display =
            name === tab ? 'block' : 'none';

        document.getElementById('tab-' + name).style.background =
            name === tab ? '#fe2c55' : '#222';
    });
}

function updateWithdrawalFields() {
    var method = document.getElementById('withdraw-method').value;
    var bank = document.getElementById('bank-details');
    var usdt = document.getElementById('usdt-wallet');

    bank.style.display = method === 'bank' ? 'block' : 'none';
    usdt.style.display = method === 'usdt' ? 'block' : 'none';

    bank.required = method === 'bank';
    usdt.required = method === 'usdt';
}

updateWithdrawalFields();
</script>

{% endblock %}
'''

template = template.replace(
    '<style>',
    '<style>'
)

main_file.write_text(main)
template_file.write_text(template)

print("PATCH APPLIED SUCCESSFULLY")
print("Dashboard and withdrawal route updated.")
print("Backups created before editing.")
