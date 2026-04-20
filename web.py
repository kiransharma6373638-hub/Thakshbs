# ============ FILE KA NAAM: osint_bot.py ============

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import sqlite3
import requests
import json
from datetime import datetime
import asyncio
import random
import string
import re
import os

# ============ CONFIGURATION ============
BOT_TOKEN = "8657913985:AAGpw4b4D-C8Gn2OAYBnaR34WYp2pQiEZVg"  # 🔴 @BotFather SE NAYA TOKEN DALO 🔴
ADMIN_IDS = [8162909171]

API_URL = "https://dhdh-hshs-dhds-six.vercel.app/api?number={}"

# ============ DATABASE SETUP ============
def init_db():
    # Purani database delete karo
    if os.path.exists('osint_bot.db'):
        os.remove('osint_bot.db')
        print("Old database deleted, creating new one...")
    
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE users (
        user_id INTEGER PRIMARY KEY, 
        username TEXT, 
        credits INTEGER DEFAULT 5, 
        is_banned INTEGER DEFAULT 0, 
        referred_by INTEGER, 
        joined_date TEXT
    )''')
    
    # Searches table
    c.execute('''CREATE TABLE searches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, 
        phone_number TEXT, 
        result_data TEXT, 
        search_date TEXT
    )''')
    
    # Redeem codes table
    c.execute('''CREATE TABLE redeem_codes (
        code TEXT PRIMARY KEY, 
        credits INTEGER, 
        used_by INTEGER, 
        is_used INTEGER DEFAULT 0, 
        created_by INTEGER, 
        created_date TEXT,
        used_date TEXT
    )''')
    
    # Admins table
    c.execute('''CREATE TABLE admins (
        user_id INTEGER PRIMARY KEY
    )''')
    
    for admin_id in ADMIN_IDS:
        c.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (admin_id,))
    
    conn.commit()
    conn.close()
    print("Database setup complete!")

# ============ CREDIT FUNCTIONS - FIXED ============
def ensure_user_exists(user_id, username):
    """Ensure user exists in database"""
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    
    if not result:
        c.execute("INSERT INTO users (user_id, username, credits, joined_date) VALUES (?, ?, ?, ?)",
                 (user_id, username, 5, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        print(f"✅ New user created: {user_id} with 5 credits")
    conn.close()
    return True

def add_credits(user_id, amount):
    ensure_user_exists(user_id, "")
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET credits = credits + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    
    c.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    new_credits = c.fetchone()[0]
    conn.close()
    print(f"✅ Added {amount} credits to {user_id}. New balance: {new_credits}")
    return True

def deduct_credit(user_id):
    """Deduct 1 credit from user"""
    ensure_user_exists(user_id, "")
    
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    
    if not result:
        conn.close()
        return False
    
    current_credits = result[0]
    
    if current_credits >= 1:
        new_credits = current_credits - 1
        c.execute("UPDATE users SET credits = ? WHERE user_id = ?", (new_credits, user_id))
        conn.commit()
        conn.close()
        print(f"✅ Deducted 1 credit from {user_id}. New balance: {new_credits}")
        return True
    else:
        conn.close()
        print(f"❌ Insufficient credits for {user_id}. Balance: {current_credits}")
        return False

def get_user_credits(user_id):
    ensure_user_exists(user_id, "")
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result[0] if result else 5

# ============ REDEEM CODE FUNCTIONS ============
def generate_redeem_code(credits, admin_id):
    code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO redeem_codes (code, credits, created_by, created_date, is_used) VALUES (?, ?, ?, ?, ?)",
             (code, credits, admin_id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 0))
    conn.commit()
    conn.close()
    print(f"✅ Generated code: {code} for {credits} credits")
    return code

def redeem_code(user_id, code):
    ensure_user_exists(user_id, "")
    
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    
    # Check if code exists and not used
    c.execute("SELECT credits, is_used FROM redeem_codes WHERE code = ?", (code,))
    result = c.fetchone()
    
    if not result:
        print(f"❌ Code {code} not found")
        conn.close()
        return None
    
    credits, is_used = result
    
    if is_used == 1:
        print(f"❌ Code {code} already used")
        conn.close()
        return None
    
    # Mark code as used
    c.execute("UPDATE redeem_codes SET is_used = 1, used_by = ?, used_date = ? WHERE code = ?", 
             (user_id, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), code))
    
    # Add credits to user
    c.execute("UPDATE users SET credits = credits + ? WHERE user_id = ?", (credits, user_id))
    conn.commit()
    
    # Get new balance
    c.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    new_balance = c.fetchone()[0]
    conn.close()
    
    print(f"✅ User {user_id} redeemed {code} for {credits} credits. New balance: {new_balance}")
    return credits

def get_all_users():
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE is_banned = 0")
    users = c.fetchall()
    conn.close()
    return [user[0] for user in users]

def is_valid_phone(phone):
    return bool(re.match(r'^[6-9]\d{9}$', phone))

# ============ SEARCH FUNCTION ============
async def search_number(phone, update, context):
    user_id = update.effective_user.id
    
    msg = await update.message.reply_text("🔍 **Searching...**\n⏳ Please wait", parse_mode='Markdown')
    
    frames = ["🔍", "🔄", "⏳", "📡", "⚡", "✨", "🎯", "💫"]
    
    for i in range(5):
        await asyncio.sleep(0.5)
        try:
            await msg.edit_text(f"{frames[i % 8]} **Processing Target Number**\n📞 `{phone}`\n{'.' * ((i % 3) + 1)}", parse_mode='Markdown')
        except:
            pass
    
    try:
        url = API_URL.format(phone)
        response = requests.get(url, timeout=20)
        
        if response.status_code == 200:
            data = response.json()
            
            if 'developer' in data:
                data['developer'] = "@thakurji500"
            
            # Save to database
            conn = sqlite3.connect('osint_bot.db')
            c = conn.cursor()
            c.execute("INSERT INTO searches (user_id, phone_number, result_data, search_date) VALUES (?, ?, ?, ?)",
                     (user_id, phone, json.dumps(data), datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            conn.commit()
            conn.close()
            
            json_output = json.dumps(data, indent=2, ensure_ascii=False)
            
            if len(json_output) > 4096:
                await msg.edit_text(f"```json\n{json_output[:3000]}\n```", parse_mode='Markdown')
                await update.message.reply_text(f"```json\n{json_output[3000:6000]}\n```", parse_mode='Markdown')
            else:
                await msg.edit_text(f"```json\n{json_output}\n```", parse_mode='Markdown')
        else:
            await msg.edit_text(f"⚠️ **API Error:** Status {response.status_code}", parse_mode='Markdown')
            
    except requests.exceptions.Timeout:
        await msg.edit_text("⚠️ **Connection Timeout!**\nTry again later.", parse_mode='Markdown')
    except Exception as e:
        await msg.edit_text(f"⚠️ **Error:** {str(e)}", parse_mode='Markdown')

# ============ MENU ============
async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or ""
    
    # Ensure user exists
    ensure_user_exists(user_id, username)
    
    credits = get_user_credits(user_id)
    
    keyboard = [
        [InlineKeyboardButton("📞 NUMBER TO INFO", callback_data='search')],
        [InlineKeyboardButton("💰 MY CREDITS", callback_data='credits')],
        [InlineKeyboardButton("👥 REFERRAL LINK", callback_data='referral')],
        [InlineKeyboardButton("🎫 REDEEM CODE", callback_data='redeem')],
        [InlineKeyboardButton("📜 MY HISTORY", callback_data='my_history')]
    ]
    
    if user_id in ADMIN_IDS:
        keyboard.append([InlineKeyboardButton("⚙️ ADMIN PANEL", callback_data='admin')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_msg = f"""
╔════════════════════════════════════════════╗
║         🌟 OSINT PHONE NUMBER BOT 🌟        ║
╠════════════════════════════════════════════╣
║  👋 Welcome {update.effective_user.first_name[:20]:<20}         ║
║  💰 Your Credits: {credits:<37}║
╠════════════════════════════════════════════╣
║  ✅ Features:                             ║
║  • 10 digit number search (1 credit)      ║
║  • Start with 5 free credits              ║
║  • Refer friends = +5 credits             ║
║  • Redeem codes = free credits            ║
╠════════════════════════════════════════════╣
║  👨‍💻 Developed by: @thakurji500            ║
╚════════════════════════════════════════════╝
"""
    
    await update.message.reply_text(welcome_msg, reply_markup=reply_markup)

# ============ BUTTON HANDLER ============
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    username = query.from_user.username or ""
    
    ensure_user_exists(user_id, username)
    
    if query.data == 'search':
        await query.edit_message_text("📞 **Send 10 digit number**\n\nExamples:\n`8084798673`\n`7991436925`\n`9116224238`\n\n⚠️ No +91 or country code needed\n\n💡 Each search costs 1 credit", parse_mode='Markdown')
        context.user_data['waiting_for_number'] = True
    
    elif query.data == 'credits':
        credits = get_user_credits(user_id)
        await query.edit_message_text(f"💰 **Your Credits:** `{credits}`\n\n💡 **How to earn:**\n• Referral: +5 credits\n• Redeem codes: +? credits", parse_mode='Markdown')
    
    elif query.data == 'referral':
        ref_link = f"https://t.me/{context.bot.username}?start=ref_{user_id}"
        await query.edit_message_text(f"👥 **Referral Link**\n\n`{ref_link}`\n\nShare this link with friends!\nYou get 5 credits per referral!", parse_mode='Markdown')
    
    elif query.data == 'redeem':
        await query.edit_message_text("🎫 **Enter Redeem Code**\n\nExample: `ABCD123XYZ`\n\nSend the code you received from admin.\n\n⚠️ Code is case-sensitive!", parse_mode='Markdown')
        context.user_data['waiting_for_redeem'] = True
    
    elif query.data == 'my_history':
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("SELECT phone_number, search_date FROM searches WHERE user_id = ? ORDER BY search_date DESC LIMIT 10", (user_id,))
        history = c.fetchall()
        conn.close()
        
        if history:
            text = "📜 **Your Search History**\n\n"
            for phone, date in history[:8]:
                text += f"📞 `{phone}` - {date[:19]}\n"
            await query.edit_message_text(text, parse_mode='Markdown')
        else:
            await query.edit_message_text("❌ No search history found!", parse_mode='Markdown')
    
    elif query.data == 'admin' and user_id in ADMIN_IDS:
        keyboard = [
            [InlineKeyboardButton("🎫 GENERATE CODE", callback_data='admin_gen_code')],
            [InlineKeyboardButton("📢 BROADCAST", callback_data='admin_broadcast')],
            [InlineKeyboardButton("👥 ALL USERS", callback_data='admin_users')],
            [InlineKeyboardButton("💰 SEND CREDITS TO ALL", callback_data='admin_send_all')],
            [InlineKeyboardButton("🔍 USER HISTORY", callback_data='admin_user_history')],
            [InlineKeyboardButton("🚫 BAN USER", callback_data='admin_ban')],
            [InlineKeyboardButton("✅ UNBAN USER", callback_data='admin_unban')],
            [InlineKeyboardButton("📊 STATS", callback_data='admin_stats')],
            [InlineKeyboardButton("➕ ADD CREDITS", callback_data='admin_add_credits')],
            [InlineKeyboardButton("🔙 BACK", callback_data='back_to_menu')]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text("⚙️ **ADMIN PANEL**", reply_markup=reply_markup, parse_mode='Markdown')
    
    elif query.data == 'admin_gen_code' and user_id in ADMIN_IDS:
        await query.edit_message_text("🎫 **Generate Code**\n\nCommand: `/gencode 10`\nExample: `/gencode 25`", parse_mode='Markdown')
    
    elif query.data == 'admin_broadcast' and user_id in ADMIN_IDS:
        await query.edit_message_text("📢 **BROADCAST MODE**\n\nSend the message you want to broadcast to all users.", parse_mode='Markdown')
        context.user_data['broadcast_mode'] = True
    
    elif query.data == 'admin_users' and user_id in ADMIN_IDS:
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("SELECT user_id, username, credits, is_banned FROM users ORDER BY joined_date DESC LIMIT 15")
        users = c.fetchall()
        conn.close()
        
        if users:
            text = "👥 **Recent Users**\n\n"
            for user in users:
                status = "🚫 BANNED" if user[3] == 1 else "✅ ACTIVE"
                text += f"🆔 `{user[0]}` | {user[2]} credits | {status}\n"
            await query.edit_message_text(text, parse_mode='Markdown')
        else:
            await query.edit_message_text("No users found!", parse_mode='Markdown')
    
    elif query.data == 'admin_send_all' and user_id in ADMIN_IDS:
        await query.edit_message_text("💰 **Send Credits to All Users**\n\nCommand: `/sendall credits`\nExample: `/sendall 5`", parse_mode='Markdown')
    
    elif query.data == 'admin_user_history' and user_id in ADMIN_IDS:
        await query.edit_message_text("🔍 **User History**\n\nCommand: `/userhistory user_id`", parse_mode='Markdown')
    
    elif query.data == 'admin_ban' and user_id in ADMIN_IDS:
        await query.edit_message_text("🚫 **Ban User**\n\nCommand: `/ban user_id`", parse_mode='Markdown')
    
    elif query.data == 'admin_unban' and user_id in ADMIN_IDS:
        await query.edit_message_text("✅ **Unban User**\n\nCommand: `/unban user_id`", parse_mode='Markdown')
    
    elif query.data == 'admin_add_credits' and user_id in ADMIN_IDS:
        await query.edit_message_text("➕ **Add Credits**\n\nCommand: `/addcredits user_id credits`\nExample: `/addcredits 8162909171 10`", parse_mode='Markdown')
    
    elif query.data == 'admin_stats' and user_id in ADMIN_IDS:
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users")
        total_users = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1")
        banned_users = c.fetchone()[0]
        c.execute("SELECT SUM(credits) FROM users")
        total_credits = c.fetchone()[0] or 0
        c.execute("SELECT COUNT(*) FROM searches")
        total_searches = c.fetchone()[0]
        conn.close()
        
        text = f"📊 **Bot Statistics**\n\n👥 Total Users: {total_users}\n🚫 Banned: {banned_users}\n💰 Total Credits: {total_credits}\n🔍 Total Searches: {total_searches}"
        await query.edit_message_text(text, parse_mode='Markdown')
    
    elif query.data == 'back_to_menu':
        await show_menu(query, user_id)

async def show_menu(query, user_id):
    credits = get_user_credits(user_id)
    
    keyboard = [
        [InlineKeyboardButton("📞 NUMBER TO INFO", callback_data='search')],
        [InlineKeyboardButton("💰 MY CREDITS", callback_data='credits')],
        [InlineKeyboardButton("👥 REFERRAL LINK", callback_data='referral')],
        [InlineKeyboardButton("🎫 REDEEM CODE", callback_data='redeem')],
        [InlineKeyboardButton("📜 MY HISTORY", callback_data='my_history')]
    ]
    
    if user_id in ADMIN_IDS:
        keyboard.append([InlineKeyboardButton("⚙️ ADMIN PANEL", callback_data='admin')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(f"🌟 **MAIN MENU**\n\n💰 Credits: {credits}", reply_markup=reply_markup, parse_mode='Markdown')

# ============ MESSAGE HANDLER - FIXED ============
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or ""
    
    # Ensure user exists in database
    ensure_user_exists(user_id, username)
    
    # Check if user is banned
    conn = sqlite3.connect('osint_bot.db')
    c = conn.cursor()
    c.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    
    if result and result[0] == 1:
        await update.message.reply_text("❌ **You are banned!**", parse_mode='Markdown')
        return
    
    # BROADCAST MODE
    if context.user_data.get('broadcast_mode'):
        if user_id in ADMIN_IDS:
            users = get_all_users()
            success_count = 0
            broadcast_msg = update.message.text
            status_msg = await update.message.reply_text(f"📢 **Broadcasting...**\n\nTotal Users: {len(users)}", parse_mode='Markdown')
            
            for user in users:
                try:
                    await context.bot.send_message(
                        user, 
                        f"📢 **ANNOUNCEMENT**\n\n{broadcast_msg}\n\n━━━━━━━━━━━━━━━━━━━━\n👨‍💻 **Developed by:** @thakurji500",
                        parse_mode='Markdown'
                    )
                    success_count += 1
                    await asyncio.sleep(0.05)
                except:
                    pass
            
            await status_msg.edit_text(f"✅ **Broadcast Complete!**\n\n📨 Sent to: `{success_count}` users", parse_mode='Markdown')
            context.user_data['broadcast_mode'] = False
        else:
            await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
            context.user_data['broadcast_mode'] = False
        return
    
    # WAITING FOR NUMBER - FIXED
    if context.user_data.get('waiting_for_number'):
        phone = update.message.text.strip()
        
        if is_valid_phone(phone):
            # Get current credits
            credits = get_user_credits(user_id)
            print(f"User {user_id} has {credits} credits")
            
            if credits > 0:
                if deduct_credit(user_id):
                    await search_number(phone, update, context)
                else:
                    await update.message.reply_text("❌ **Failed to deduct credit!**\n\nPlease try again.", parse_mode='Markdown')
            else:
                await update.message.reply_text(
                    "❌ **No credits left!**\n\n"
                    "💡 **How to get credits:**\n"
                    "• Share your referral link\n"
                    "• Use a redeem code\n"
                    "• Contact admin",
                    parse_mode='Markdown'
                )
        else:
            await update.message.reply_text(
                "❌ **Invalid number!**\n\n"
                "Send 10 digit number only.\n"
                "Example: `8084798673`",
                parse_mode='Markdown'
            )
        
        context.user_data['waiting_for_number'] = False
        return
    
    # WAITING FOR REDEEM CODE
    if context.user_data.get('waiting_for_redeem'):
        code = update.message.text.strip().upper()
        print(f"Redeeming code: {code} for user: {user_id}")
        
        credits = redeem_code(user_id, code)
        
        if credits:
            new_total = get_user_credits(user_id)
            await update.message.reply_text(
                f"✅ **Redeem Successful!**\n\n"
                f"🎁 You received `{credits}` credits!\n"
                f"💰 Your total credits: `{new_total}`\n\n"
                f"🔍 Now you can search {new_total} numbers!",
                parse_mode='Markdown'
            )
        else:
            await update.message.reply_text(
                "❌ **Invalid or Used Code!**\n\n"
                "💡 **Tips:**\n"
                "• Codes are case-sensitive\n"
                "• Each code can only be used once\n"
                "• Check if you typed correctly",
                parse_mode='Markdown'
            )
        
        context.user_data['waiting_for_redeem'] = False
        return

# ============ START COMMAND ============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username or "NoUsername"
    
    # Ensure user exists
    ensure_user_exists(user_id, username)
    
    # Check referral
    referred_by = None
    if context.args and len(context.args) > 0 and context.args[0].startswith('ref_'):
        try:
            referred_by = int(context.args[0].split('_')[1])
            if referred_by != user_id:
                add_credits(referred_by, 5)
                await context.bot.send_message(
                    referred_by, 
                    f"🎉 **New Referral!**\n\n@{username} joined using your link!\nYou got **5 credits**!",
                    parse_mode='Markdown'
                )
        except:
            pass
    
    await update.message.reply_text(
        f"🎉 **Welcome {update.effective_user.first_name}!**\n\n"
        f"✅ You received **5 free credits**!\n"
        f"📞 Send any 10 digit number to search.\n\n"
        f"Example: `8084798673`\n\n"
        f"👇 **Type /menu to open menu**",
        parse_mode='Markdown'
    )
    
    await menu(update, context)

# ============ ADMIN COMMANDS ============
async def generate_code_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        credits = int(context.args[0])
        code = generate_redeem_code(credits, update.effective_user.id)
        await update.message.reply_text(
            f"✅ **Redeem Code Generated!**\n\n"
            f"📝 **Code:** `{code}`\n"
            f"💰 **Credits:** `{credits}`\n\n"
            f"User can redeem using: `/menu` → `REDEEM CODE`",
            parse_mode='Markdown'
        )
    except:
        await update.message.reply_text("❌ **Usage:** `/gencode credits`\n**Example:** `/gencode 10`", parse_mode='Markdown')

async def add_credits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        user_id = int(context.args[0])
        amount = int(context.args[1])
        add_credits(user_id, amount)
        new_credits = get_user_credits(user_id)
        await update.message.reply_text(
            f"✅ **Credits Added!**\n\n"
            f"👤 User: `{user_id}`\n"
            f"➕ Added: `{amount}` credits\n"
            f"💰 New Balance: `{new_credits}`",
            parse_mode='Markdown'
        )
    except:
        await update.message.reply_text("❌ **Usage:** `/addcredits user_id credits`\n**Example:** `/addcredits 8162909171 10`", parse_mode='Markdown')

async def send_all_credits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        amount = int(context.args[0])
        users = get_all_users()
        count = 0
        status_msg = await update.message.reply_text(f"💰 **Sending {amount} credits to all users...**", parse_mode='Markdown')
        
        for user_id in users:
            add_credits(user_id, amount)
            count += 1
            await asyncio.sleep(0.05)
        
        await status_msg.edit_text(f"✅ **Success!**\n\nSent `{amount}` credits to `{count}` users", parse_mode='Markdown')
    except:
        await update.message.reply_text("❌ **Usage:** `/sendall credits`\n**Example:** `/sendall 5`", parse_mode='Markdown')

async def ban_user_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        user_id = int(context.args[0])
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"🚫 User `{user_id}` has been banned!", parse_mode='Markdown')
    except:
        await update.message.reply_text("❌ **Usage:** `/ban user_id`", parse_mode='Markdown')

async def unban_user_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        user_id = int(context.args[0])
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ User `{user_id}` has been unbanned!", parse_mode='Markdown')
    except:
        await update.message.reply_text("❌ **Usage:** `/unban user_id`", parse_mode='Markdown')

async def user_history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in ADMIN_IDS:
        await update.message.reply_text("❌ You are not an admin!", parse_mode='Markdown')
        return
    
    try:
        user_id = int(context.args[0])
        conn = sqlite3.connect('osint_bot.db')
        c = conn.cursor()
        c.execute("SELECT phone_number, search_date FROM searches WHERE user_id = ? ORDER BY search_date DESC LIMIT 10", (user_id,))
        history = c.fetchall()
        conn.close()
        
        if history:
            text = f"📜 **Search History for User {user_id}**\n\n"
            for phone, date in history:
                text += f"📞 `{phone}` - {date[:19]}\n"
            await update.message.reply_text(text, parse_mode='Markdown')
        else:
            await update.message.reply_text(f"No search history found for user {user_id}", parse_mode='Markdown')
    except:
        await update.message.reply_text("❌ **Usage:** `/userhistory user_id`", parse_mode='Markdown')

# ============ MAIN ============
def main():
    print("=" * 50)
    print("Initializing database...")
    init_db()
    
    print("Starting OSINT Bot...")
    print(f"Bot Token: {BOT_TOKEN[:15]}...")
    print(f"Admin IDs: {ADMIN_IDS}")
    print("=" * 50)
    
    try:
        app = Application.builder().token(BOT_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("menu", menu))
        app.add_handler(CommandHandler("gencode", generate_code_command))
        app.add_handler(CommandHandler("addcredits", add_credits_command))
        app.add_handler(CommandHandler("sendall", send_all_credits_command))
        app.add_handler(CommandHandler("ban", ban_user_command))
        app.add_handler(CommandHandler("unban", unban_user_command))
        app.add_handler(CommandHandler("userhistory", user_history_command))
        app.add_handler(CallbackQueryHandler(button_handler))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        
        print("✅ Bot is running! Developed by @thakurji500")
        print("=" * 50)
        app.run_polling()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print("Please check your BOT_TOKEN!")

if __name__ == "__main__":
    main()