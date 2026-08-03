#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LUXEMART PRO - Complete Telegram Web App E-Commerce System
All-in-One Professional Marketplace Solution
Code Master Ascendant v1.0
"""

import os
import sys
import json
import time
import uuid
import hashlib
import secrets
import logging
import threading
import traceback
import sqlite3
import base64
from datetime import datetime, timedelta
from functools import wraps
from typing import Dict, List, Tuple, Any, Optional, Union
from contextlib import contextmanager
from io import BytesIO

# Telegram Bot
import telebot
from telebot import types as tb_types
from telebot.util import quick_markup

# Flask Web Server
from flask import Flask, request, jsonify, render_template_string, session, redirect, url_for, make_response
from flask_cors import CORS

# Security
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix

# ============================================================
# CONFIGURATION SETTINGS - MODIFY THESE BEFORE RUNNING
# ============================================================
TOKEN = "8042226470:AAFMsgQdrX2SCl5JcbUtrkMGEzwwVRiAStE"  # Replace with your actual bot token
OWNER_ID = 8024838167  # Replace with your Telegram user ID
ADMIN_GROUP_ID = -1003289913901  # Replace with your admin group ID
SUPPORT_GROUP_ID = -1003289913901  # Replace with support group ID

# Developer Account
DEV_USERNAME = "flix123#"
DEV_PASSWORD = "flix123#"
DEV_FULLNAME = "System Developer"

# Web Server Settings
WEB_HOST = "0.0.0.0"
WEB_PORT = 5000
WEB_SECRET_KEY = secrets.token_hex(32)

# Database Settings
DATABASE_NAME = "luxemart_pro.db"

# Store Default Settings
STORE_NAME = "LUXEMART PRO"
STORE_CURRENCY = "USD"
STORE_DESCRIPTION = "Premium Digital Marketplace"
STORE_LOGO_URL = ""
STORE_BANNER_URL = ""

# Points Default Settings
POINTS_ENABLED = True
POINTS_SIGNUP_BONUS = 50
POINTS_DAILY_REWARD = 10
POINTS_REFERRAL_REWARD = 25
POINTS_PER_PURCHASE_PERCENT = 5  # 5% of purchase price as points

# Feature Toggles
REGISTRATION_ENABLED = True
FORCE_SUBSCRIBE_ENABLED = False
COUPONS_ENABLED = True
WHEEL_ENABLED = True
DAILY_REWARD_ENABLED = True
REFERRAL_ENABLED = True
REVIEWS_ENABLED = True
MAINTENANCE_MODE = False

# ============================================================
# LOGGING CONFIGURATION
# ============================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('luxemart.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("LUXEMART")

# ============================================================
# GLOBAL LOCKS FOR THREAD SAFETY
# ============================================================
db_lock = threading.Lock()
user_lock = threading.Lock()
order_lock = threading.Lock()

# ============================================================
# DATABASE MANAGER
# ============================================================
class DatabaseManager:
    """
    Centralized Database Manager using SQLite
    Handles all CRUD operations with thread safety
    """
    
    def __init__(self, db_name: str = DATABASE_NAME):
        self.db_name = db_name
        self.init_database()
    
    @contextmanager
    def get_connection(self):
        """Thread-safe database connection context manager"""
        with db_lock:
            conn = sqlite3.connect(self.db_name, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"Database error: {e}")
                raise
            finally:
                conn.close()
    
    def init_database(self):
        """Initialize all database tables"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    full_name TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    avatar_url TEXT DEFAULT '',
                    points INTEGER DEFAULT 0,
                    level INTEGER DEFAULT 1,
                    referral_code TEXT UNIQUE,
                    referred_by INTEGER DEFAULT NULL,
                    referral_count INTEGER DEFAULT 0,
                    total_spent REAL DEFAULT 0.0,
                    total_orders INTEGER DEFAULT 0,
                    is_banned INTEGER DEFAULT 0,
                    is_vip INTEGER DEFAULT 0,
                    language TEXT DEFAULT 'ar',
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    last_login TEXT DEFAULT NULL,
                    last_activity TEXT DEFAULT NULL,
                    is_developer INTEGER DEFAULT 0,
                    FOREIGN KEY (referred_by) REFERENCES users(id) ON DELETE SET NULL
                )
            ''')
            
            # Developer/Admin accounts table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    role TEXT DEFAULT 'admin',
                    permissions TEXT DEFAULT 'all',
                    added_by INTEGER,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    is_active INTEGER DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (added_by) REFERENCES users(id) ON DELETE SET NULL
                )
            ''')
            
            # Products table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    price REAL NOT NULL DEFAULT 0.0,
                    old_price REAL DEFAULT NULL,
                    discount_percent INTEGER DEFAULT 0,
                    image_url TEXT DEFAULT '',
                    video_url TEXT DEFAULT '',
                    category_id INTEGER DEFAULT NULL,
                    stock INTEGER DEFAULT 0,
                    delivery_type TEXT DEFAULT 'manual',
                    is_featured INTEGER DEFAULT 0,
                    is_new INTEGER DEFAULT 0,
                    is_vip INTEGER DEFAULT 0,
                    is_limited INTEGER DEFAULT 0,
                    is_hidden INTEGER DEFAULT 0,
                    points_only INTEGER DEFAULT 0,
                    points_price INTEGER DEFAULT 0,
                    points_reward INTEGER DEFAULT 0,
                    auto_delivery_data TEXT DEFAULT NULL,
                    status TEXT DEFAULT 'active',
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
                )
            ''')
            
            # Categories table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    name_ar TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    image_url TEXT DEFAULT '',
                    sort_order INTEGER DEFAULT 0,
                    is_visible INTEGER DEFAULT 1,
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # Orders table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_number TEXT UNIQUE NOT NULL,
                    user_id INTEGER NOT NULL,
                    total_amount REAL NOT NULL DEFAULT 0.0,
                    discount_amount REAL DEFAULT 0.0,
                    coupon_code TEXT DEFAULT NULL,
                    points_used INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'new',
                    payment_method TEXT DEFAULT 'manual',
                    payment_status TEXT DEFAULT 'pending',
                    delivery_method TEXT DEFAULT 'manual',
                    delivery_data TEXT DEFAULT NULL,
                    admin_notes TEXT DEFAULT '',
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                    completed_at TEXT DEFAULT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Order items table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    product_name TEXT NOT NULL,
                    quantity INTEGER DEFAULT 1,
                    unit_price REAL NOT NULL,
                    total_price REAL NOT NULL,
                    delivered INTEGER DEFAULT 0,
                    delivery_data TEXT DEFAULT NULL,
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
                )
            ''')
            
            # Cart table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS cart (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER DEFAULT 1,
                    added_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                    UNIQUE(user_id, product_id)
                )
            ''')
            
            # Points history table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS points_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    points INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    reference_id INTEGER DEFAULT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Coupons table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS coupons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    code TEXT UNIQUE NOT NULL,
                    type TEXT DEFAULT 'percentage',
                    value REAL NOT NULL DEFAULT 0.0,
                    min_purchase REAL DEFAULT 0.0,
                    max_uses INTEGER DEFAULT 0,
                    used_count INTEGER DEFAULT 0,
                    expires_at TEXT DEFAULT NULL,
                    is_active INTEGER DEFAULT 1,
                    created_by INTEGER DEFAULT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
                )
            ''')
            
            # Referral tracking table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS referrals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    referrer_id INTEGER NOT NULL,
                    referred_id INTEGER NOT NULL,
                    reward_given INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (referrer_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (referred_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Reviews table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    order_id INTEGER DEFAULT NULL,
                    rating INTEGER NOT NULL DEFAULT 5,
                    comment TEXT DEFAULT '',
                    is_visible INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE SET NULL
                )
            ''')
            
            # Support tickets table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS support_tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    subject TEXT DEFAULT '',
                    message TEXT NOT NULL,
                    status TEXT DEFAULT 'open',
                    priority TEXT DEFAULT 'normal',
                    admin_response TEXT DEFAULT NULL,
                    responded_by INTEGER DEFAULT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                    closed_at TEXT DEFAULT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Support messages table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS support_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id INTEGER NOT NULL,
                    sender_type TEXT NOT NULL,
                    sender_id INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (ticket_id) REFERENCES support_tickets(id) ON DELETE CASCADE
                )
            ''')
            
            # Broadcast history table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS broadcast_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_type TEXT DEFAULT 'text',
                    content TEXT NOT NULL,
                    target_count INTEGER DEFAULT 0,
                    sent_count INTEGER DEFAULT 0,
                    failed_count INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # Daily reward tracking
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS daily_rewards (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    reward_points INTEGER DEFAULT 0,
                    claimed_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Wheel spin tracking
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS wheel_spins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    prize_name TEXT NOT NULL,
                    prize_value INTEGER DEFAULT 0,
                    spin_date TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Wheel prizes configuration
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS wheel_prizes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    value INTEGER DEFAULT 0,
                    probability REAL DEFAULT 10.0,
                    is_active INTEGER DEFAULT 1
                )
            ''')
            
            # Tasks/Missions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS missions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    required_action TEXT NOT NULL,
                    required_count INTEGER DEFAULT 1,
                    points_reward INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # Mission progress table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS mission_progress (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    mission_id INTEGER NOT NULL,
                    current_count INTEGER DEFAULT 0,
                    completed INTEGER DEFAULT 0,
                    completed_at TEXT DEFAULT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (mission_id) REFERENCES missions(id) ON DELETE CASCADE
                )
            ''')
            
            # Forced channels table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS forced_channels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel_username TEXT NOT NULL,
                    channel_id TEXT DEFAULT '',
                    channel_name TEXT DEFAULT '',
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # System settings table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT DEFAULT '',
                    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # System logs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS system_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    log_type TEXT DEFAULT 'info',
                    action TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    user_id INTEGER DEFAULT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # Payment methods table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS payment_methods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    instructions TEXT DEFAULT '',
                    is_active INTEGER DEFAULT 1,
                    sort_order INTEGER DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                )
            ''')
            
            # Payment proofs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS payment_proofs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    proof_data TEXT DEFAULT '',
                    status TEXT DEFAULT 'pending',
                    reviewed_by INTEGER DEFAULT NULL,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            
            # Offers/Deals table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS offers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    product_id INTEGER DEFAULT NULL,
                    discount_percent INTEGER DEFAULT 0,
                    discount_amount REAL DEFAULT 0.0,
                    start_date TEXT DEFAULT NULL,
                    end_date TEXT DEFAULT NULL,
                    is_active INTEGER DEFAULT 1,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
                )
            ''')
            
            # Navigation menu settings
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS navigation_menu (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    menu_key TEXT UNIQUE NOT NULL,
                    label_ar TEXT NOT NULL,
                    label_en TEXT NOT NULL,
                    icon TEXT DEFAULT '',
                    sort_order INTEGER DEFAULT 0,
                    is_visible INTEGER DEFAULT 1,
                    url_path TEXT DEFAULT ''
                )
            ''')
            
            # Create default menu items
            self._create_default_navigation(cursor)
            
            # Create developer account
            self._create_developer_account(cursor)
            
            # Create default settings
            self._create_default_settings(cursor)
            
            # Create default wheel prizes
            self._create_default_wheel_prizes(cursor)
            
            # Create default missions
            self._create_default_missions(cursor)
            
            # Create default payment methods
            self._create_default_payment_methods(cursor)
            
            # Create default categories
            self._create_default_categories(cursor)
            
            logger.info("Database initialized successfully with all tables")
    
    def _create_default_navigation(self, cursor):
        """Create default navigation menu items"""
        default_items = [
            ('home', 'الرئيسية', 'Home', 'home', 1, 1, 'home'),
            ('store', 'المتجر', 'Store', 'store', 2, 1, 'store'),
            ('categories', 'الأقسام', 'Categories', 'category', 3, 1, 'categories'),
            ('rewards', 'المكافآت', 'Rewards', 'gift', 4, 1, 'rewards'),
            ('orders', 'الطلبات', 'Orders', 'receipt', 5, 1, 'orders'),
            ('account', 'الحساب', 'Account', 'user', 6, 1, 'account'),
        ]
        for item in default_items:
            cursor.execute('''
                INSERT OR IGNORE INTO navigation_menu (menu_key, label_ar, label_en, icon, sort_order, is_visible, url_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', item)
    
    def _create_developer_account(self, cursor):
        """Create default developer account"""
        cursor.execute("SELECT id FROM users WHERE username = ?", (DEV_USERNAME,))
        if not cursor.fetchone():
            password_hash = generate_password_hash(DEV_PASSWORD)
            referral_code = f"DEV{secrets.token_hex(4).upper()}"
            cursor.execute('''
                INSERT INTO users (telegram_id, username, password_hash, full_name, referral_code, is_developer, level, points)
                VALUES (?, ?, ?, ?, ?, 1, 99, 999999)
            ''', (OWNER_ID, DEV_USERNAME, password_hash, DEV_FULLNAME, referral_code))
            
            user_id = cursor.lastrowid
            cursor.execute('''
                INSERT INTO admins (user_id, role, permissions, added_by)
                VALUES (?, 'owner', 'all', ?)
            ''', (user_id, user_id))
    
    def _create_default_settings(self, cursor):
        """Insert default system settings"""
        defaults = {
            'store_name': STORE_NAME,
            'store_currency': STORE_CURRENCY,
            'store_description': STORE_DESCRIPTION,
            'store_logo_url': STORE_LOGO_URL,
            'store_banner_url': STORE_BANNER_URL,
            'registration_enabled': str(REGISTRATION_ENABLED),
            'force_subscribe': str(FORCE_SUBSCRIBE_ENABLED),
            'coupons_enabled': str(COUPONS_ENABLED),
            'wheel_enabled': str(WHEEL_ENABLED),
            'daily_reward_enabled': str(DAILY_REWARD_ENABLED),
            'referral_enabled': str(REFERRAL_ENABLED),
            'reviews_enabled': str(REVIEWS_ENABLED),
            'maintenance_mode': str(MAINTENANCE_MODE),
            'points_signup_bonus': str(POINTS_SIGNUP_BONUS),
            'points_daily_reward': str(POINTS_DAILY_REWARD),
            'points_referral_reward': str(POINTS_REFERRAL_REWARD),
            'points_per_purchase_percent': str(POINTS_PER_PURCHASE_PERCENT),
            'points_enabled': str(POINTS_ENABLED),
            'web_port': str(WEB_PORT),
            'web_host': WEB_HOST,
            'primary_color': '#6C5CE7',
            'secondary_color': '#A29BFE',
            'accent_color': '#FD79A8',
            'bg_color': '#0F0F1A',
            'surface_color': '#1A1A2E',
            'text_color': '#FFFFFF',
            'text_secondary_color': '#B0B0C0',
        }
        for key, value in defaults.items():
            cursor.execute('''
                INSERT OR REPLACE INTO settings (key, value, updated_at)
                VALUES (?, ?, datetime('now', 'localtime'))
            ''', (key, value))
    
    def _create_default_wheel_prizes(self, cursor):
        """Create default wheel prizes"""
        prizes = [
            ('100 Points', 100, 10.0),
            ('50 Points', 50, 20.0),
            ('25 Points', 25, 25.0),
            ('10 Points', 10, 30.0),
            ('5 Points', 5, 10.0),
            ('Coupon 5%', 0, 3.0),
            ('Bonus 200', 200, 1.5),
            ('Try Again', 0, 0.5),
        ]
        for prize in prizes:
            cursor.execute('''
                INSERT OR IGNORE INTO wheel_prizes (name, value, probability)
                VALUES (?, ?, ?)
            ''', prize)
    
    def _create_default_missions(self, cursor):
        """Create default daily missions"""
        missions = [
            ('Daily Login', 'Log in to the application', 'login', 1, 5),
            ('Visit Store', 'Browse the store section', 'visit_store', 1, 3),
            ('Visit Rewards', 'Check the rewards section', 'visit_rewards', 1, 3),
            ('Complete Profile', 'Fill your profile information', 'complete_profile', 1, 20),
            ('First Purchase', 'Make your first purchase', 'purchase', 1, 50),
        ]
        for mission in missions:
            cursor.execute('''
                INSERT OR IGNORE INTO missions (title, description, required_action, required_count, points_reward)
                VALUES (?, ?, ?, ?, ?)
            ''', mission)
    
    def _create_default_payment_methods(self, cursor):
        """Create default payment methods"""
        methods = [
            ('Bank Transfer', 'Transfer to bank account', 'Bank transfer details here...', 1),
            ('PayPal', 'Pay via PayPal', 'PayPal email here...', 2),
            ('Crypto USDT', 'Pay via USDT (TRC20)', 'USDT wallet address here...', 3),
        ]
        for method in methods:
            cursor.execute('''
                INSERT OR IGNORE INTO payment_methods (name, description, instructions, sort_order)
                VALUES (?, ?, ?, ?)
            ''', method)
    
    def _create_default_categories(self, cursor):
        """Create default product categories"""
        categories = [
            ('Digital Products', 'منتجات رقمية', 'Digital software and keys', 1),
            ('Gaming', 'ألعاب', 'Gaming accounts and items', 2),
            ('Services', 'خدمات', 'Professional services', 3),
            ('VIP Access', 'VIP', 'Premium access and memberships', 4),
        ]
        for cat in categories:
            cursor.execute('''
                INSERT OR IGNORE INTO categories (name, name_ar, description, sort_order)
                VALUES (?, ?, ?, ?)
            ''', cat)

    def get_setting(self, key: str, default: str = '') -> str:
        """Get a setting value from database"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
                row = cursor.fetchone()
                return row['value'] if row else default
        except Exception as e:
            logger.error(f"Error getting setting {key}: {e}")
            return default
    
    def set_setting(self, key: str, value: str) -> bool:
        """Set a setting value in database"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO settings (key, value, updated_at)
                    VALUES (?, ?, datetime('now', 'localtime'))
                ''', (key, str(value)))
                return True
        except Exception as e:
            logger.error(f"Error setting {key}: {e}")
            return False
    
    def get_all_settings(self) -> Dict[str, str]:
        """Get all settings as dictionary"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT key, value FROM settings")
                return {row['key']: row['value'] for row in cursor.fetchall()}
        except Exception as e:
            logger.error(f"Error getting all settings: {e}")
            return {}
    
    def log_activity(self, log_type: str, action: str, details: str = '', user_id: int = None):
        """Log system activity"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO system_logs (log_type, action, details, user_id)
                    VALUES (?, ?, ?, ?)
                ''', (log_type, action, details, user_id))
        except Exception as e:
            logger.error(f"Error logging activity: {e}")

# Initialize global database instance
db = DatabaseManager()
# ============================================================
# USER MANAGER
# ============================================================
class UserManager:
    """Complete user management system with authentication"""
    
    @staticmethod
    def create_user(telegram_id: int, username: str, password: str, full_name: str = '', 
                    language: str = 'ar', referred_by: str = None) -> Tuple[bool, str, Optional[int]]:
        """
        Create a new user account
        Returns: (success, message, user_id)
        """
        try:
            # Validate username
            if len(username) < 3:
                return False, "Username must be at least 3 characters", None
            
            # Check if username exists
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users WHERE username = ? OR telegram_id = ?", 
                             (username, telegram_id))
                if cursor.fetchone():
                    return False, "Username or Telegram ID already registered", None
                
                # Hash password
                password_hash = generate_password_hash(password)
                referral_code = f"RF{secrets.token_hex(4).upper()}"
                
                # Handle referral
                referrer_id = None
                if referred_by:
                    cursor.execute("SELECT id FROM users WHERE referral_code = ?", (referred_by,))
                    ref_row = cursor.fetchone()
                    if ref_row:
                        referrer_id = ref_row['id']
                
                # Get signup bonus
                signup_bonus = int(db.get_setting('points_signup_bonus', '50'))
                
                cursor.execute('''
                    INSERT INTO users (telegram_id, username, password_hash, full_name, 
                                      referral_code, referred_by, language, points)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (telegram_id, username, password_hash, full_name, 
                      referral_code, referrer_id, language, signup_bonus))
                
                user_id = cursor.lastrowid
                
                # Handle referral reward
                if referrer_id:
                    cursor.execute('''
                        INSERT INTO referrals (referrer_id, referred_id)
                        VALUES (?, ?)
                    ''', (referrer_id, user_id))
                    
                    cursor.execute('''
                        UPDATE users SET referral_count = referral_count + 1 WHERE id = ?
                    ''', (referrer_id,))
                    
                    referral_reward = int(db.get_setting('points_referral_reward', '25'))
                    cursor.execute('''
                        UPDATE users SET points = points + ? WHERE id = ?
                    ''', (referral_reward, referrer_id))
                    
                    cursor.execute('''
                        INSERT INTO points_history (user_id, points, reason, reference_id)
                        VALUES (?, ?, 'referral_reward', ?)
                    ''', (referrer_id, referral_reward, user_id))
                
                # Log signup bonus
                if signup_bonus > 0:
                    cursor.execute('''
                        INSERT INTO points_history (user_id, points, reason)
                        VALUES (?, ?, 'signup_bonus')
                    ''', (user_id, signup_bonus))
                
                db.log_activity('user', 'user_created', f"User {username} created", user_id)
                return True, "Account created successfully", user_id
                
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return False, f"System error: {str(e)}", None
    
    @staticmethod
    def authenticate(username: str, password: str) -> Tuple[bool, str, Optional[Dict]]:
        """Authenticate user login"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM users WHERE username = ? AND is_banned = 0
                ''', (username,))
                user = cursor.fetchone()
                
                if not user:
                    return False, "Invalid username or password", None
                
                if not check_password_hash(user['password_hash'], password):
                    return False, "Invalid username or password", None
                
                # Update last login
                cursor.execute('''
                    UPDATE users SET last_login = datetime('now', 'localtime'),
                    last_activity = datetime('now', 'localtime')
                    WHERE id = ?
                ''', (user['id'],))
                
                db.log_activity('auth', 'login', f"User {username} logged in", user['id'])
                
                user_dict = dict(user)
                user_dict.pop('password_hash', None)
                return True, "Login successful", user_dict
                
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False, f"System error: {str(e)}", None
    
    @staticmethod
    def get_user_by_id(user_id: int) -> Optional[Dict]:
        """Get user by ID"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
                row = cursor.fetchone()
                if row:
                    user_dict = dict(row)
                    user_dict.pop('password_hash', None)
                    return user_dict
                return None
        except Exception as e:
            logger.error(f"Error getting user {user_id}: {e}")
            return None
    
    @staticmethod
    def get_user_by_telegram_id(telegram_id: int) -> Optional[Dict]:
        """Get user by Telegram ID"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
                row = cursor.fetchone()
                if row:
                    user_dict = dict(row)
                    user_dict.pop('password_hash', None)
                    return user_dict
                return None
        except Exception as e:
            logger.error(f"Error getting user by telegram {telegram_id}: {e}")
            return None
    
    @staticmethod
    def update_user(user_id: int, **kwargs) -> bool:
        """Update user fields"""
        allowed_fields = ['full_name', 'phone', 'email', 'avatar_url', 'language', 'level']
        update_data = {k: v for k, v in kwargs.items() if k in allowed_fields}
        
        if not update_data:
            return False
        
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                set_clause = ', '.join([f"{k} = ?" for k in update_data.keys()])
                values = list(update_data.values()) + [user_id]
                cursor.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
                db.log_activity('user', 'user_updated', f"User {user_id} updated", user_id)
                return True
        except Exception as e:
            logger.error(f"Error updating user {user_id}: {e}")
            return False
    
    @staticmethod
    def add_points(user_id: int, points: int, reason: str = 'manual', reference_id: int = None) -> bool:
        """Add points to user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET points = points + ? WHERE id = ?", (points, user_id))
                cursor.execute('''
                    INSERT INTO points_history (user_id, points, reason, reference_id)
                    VALUES (?, ?, ?, ?)
                ''', (user_id, points, reason, reference_id))
                db.log_activity('points', 'points_added', f"Added {points} points to user {user_id}", user_id)
                return True
        except Exception as e:
            logger.error(f"Error adding points to {user_id}: {e}")
            return False
    
    @staticmethod
    def deduct_points(user_id: int, points: int, reason: str = 'manual') -> bool:
        """Deduct points from user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT points FROM users WHERE id = ?", (user_id,))
                user = cursor.fetchone()
                if not user or user['points'] < points:
                    return False
                cursor.execute("UPDATE users SET points = points - ? WHERE id = ?", (points, user_id))
                cursor.execute('''
                    INSERT INTO points_history (user_id, points, reason)
                    VALUES (?, ?, ?)
                ''', (user_id, -points, reason))
                return True
        except Exception as e:
            logger.error(f"Error deducting points from {user_id}: {e}")
            return False
    
    @staticmethod
    def ban_user(user_id: int) -> bool:
        """Ban a user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET is_banned = 1 WHERE id = ?", (user_id,))
                db.log_activity('user', 'user_banned', f"User {user_id} banned", user_id)
                return True
        except Exception as e:
            logger.error(f"Error banning user {user_id}: {e}")
            return False
    
    @staticmethod
    def unban_user(user_id: int) -> bool:
        """Unban a user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE users SET is_banned = 0 WHERE id = ?", (user_id,))
                db.log_activity('user', 'user_unbanned', f"User {user_id} unbanned", user_id)
                return True
        except Exception as e:
            logger.error(f"Error unbanning user {user_id}: {e}")
            return False
    
    @staticmethod
    def delete_user(user_id: int) -> bool:
        """Delete user account"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM users WHERE id = ? AND is_developer = 0", (user_id,))
                db.log_activity('user', 'user_deleted', f"User {user_id} deleted", user_id)
                return True
        except Exception as e:
            logger.error(f"Error deleting user {user_id}: {e}")
            return False
    
    @staticmethod
    def get_all_users(limit: int = 100, offset: int = 0, search: str = '') -> List[Dict]:
        """Get all users with optional search"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                if search:
                    cursor.execute('''
                        SELECT id, telegram_id, username, full_name, points, level, 
                               referral_count, total_orders, total_spent, is_banned, 
                               is_vip, language, created_at, last_login
                        FROM users 
                        WHERE username LIKE ? OR full_name LIKE ? OR telegram_id LIKE ?
                        ORDER BY id DESC LIMIT ? OFFSET ?
                    ''', (f'%{search}%', f'%{search}%', f'%{search}%', limit, offset))
                else:
                    cursor.execute('''
                        SELECT id, telegram_id, username, full_name, points, level,
                               referral_count, total_orders, total_spent, is_banned,
                               is_vip, language, created_at, last_login
                        FROM users ORDER BY id DESC LIMIT ? OFFSET ?
                    ''', (limit, offset))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting users: {e}")
            return []
    
    @staticmethod
    def get_user_count() -> int:
        """Get total user count"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) as count FROM users")
                return cursor.fetchone()['count']
        except Exception as e:
            logger.error(f"Error counting users: {e}")
            return 0
    
    @staticmethod
    def mask_username(username: str) -> str:
        """Mask username for privacy: show first 2 chars only"""
        if len(username) <= 2:
            return username + "****"
        return username[:2] + "****"
    
    @staticmethod
    def mask_id(user_id: int) -> str:
        """Mask user ID for privacy: show last 4 digits"""
        id_str = str(user_id)
        if len(id_str) <= 4:
            return "****" + id_str
        return "****" + id_str[-4:]
    
    @staticmethod
    def is_admin(user_id: int) -> bool:
        """Check if user is an admin"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT a.* FROM admins a 
                    JOIN users u ON a.user_id = u.id 
                    WHERE u.id = ? OR u.telegram_id = ?
                ''', (user_id, user_id))
                return cursor.fetchone() is not None
        except Exception:
            return False
    
    @staticmethod
    def is_developer(user_id: int) -> bool:
        """Check if user is the developer"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users WHERE (id = ? OR telegram_id = ?) AND is_developer = 1", 
                             (user_id, user_id))
                return cursor.fetchone() is not None
        except Exception:
            return False

# ============================================================
# PRODUCT MANAGER
# ============================================================
class ProductManager:
    """Complete product management system"""
    
    @staticmethod
    def add_product(name: str, price: float, category_id: int = None, description: str = '',
                    image_url: str = '', video_url: str = '', stock: int = 0,
                    delivery_type: str = 'manual', old_price: float = None,
                    auto_delivery_data: str = None, **kwargs) -> Tuple[bool, str, Optional[int]]:
        """Add a new product"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO products (name, price, category_id, description, image_url,
                                         video_url, stock, delivery_type, old_price,
                                         auto_delivery_data, is_featured, is_new, is_vip,
                                         is_limited, is_hidden, points_only, points_price, points_reward)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    name, price, category_id, description, image_url,
                    video_url, stock, delivery_type, old_price,
                    auto_delivery_data,
                    kwargs.get('is_featured', 0),
                    kwargs.get('is_new', 1),
                    kwargs.get('is_vip', 0),
                    kwargs.get('is_limited', 0),
                    kwargs.get('is_hidden', 0),
                    kwargs.get('points_only', 0),
                    kwargs.get('points_price', 0),
                    kwargs.get('points_reward', 0)
                ))
                product_id = cursor.lastrowid
                db.log_activity('product', 'product_added', f"Product '{name}' added")
                return True, "Product added successfully", product_id
        except Exception as e:
            logger.error(f"Error adding product: {e}")
            return False, str(e), None
    
    @staticmethod
    def update_product(product_id: int, **kwargs) -> bool:
        """Update product fields"""
        allowed_fields = [
            'name', 'price', 'category_id', 'description', 'image_url', 'video_url',
            'stock', 'delivery_type', 'old_price', 'auto_delivery_data', 'is_featured',
            'is_new', 'is_vip', 'is_limited', 'is_hidden', 'points_only', 'points_price',
            'points_reward', 'status', 'discount_percent'
        ]
        update_data = {k: v for k, v in kwargs.items() if k in allowed_fields}
        if not update_data:
            return False
        
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                update_data['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                set_clause = ', '.join([f"{k} = ?" for k in update_data.keys()])
                values = list(update_data.values()) + [product_id]
                cursor.execute(f"UPDATE products SET {set_clause} WHERE id = ?", values)
                db.log_activity('product', 'product_updated', f"Product {product_id} updated")
                return True
        except Exception as e:
            logger.error(f"Error updating product {product_id}: {e}")
            return False
    
    @staticmethod
    def delete_product(product_id: int) -> bool:
        """Delete a product"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
                db.log_activity('product', 'product_deleted', f"Product {product_id} deleted")
                return True
        except Exception as e:
            logger.error(f"Error deleting product {product_id}: {e}")
            return False
    
    @staticmethod
    def get_product(product_id: int) -> Optional[Dict]:
        """Get single product by ID"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT p.*, c.name as category_name, c.name_ar as category_name_ar
                    FROM products p
                    LEFT JOIN categories c ON p.category_id = c.id
                    WHERE p.id = ?
                ''', (product_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting product {product_id}: {e}")
            return None
    
    @staticmethod
    def get_all_products(category_id: int = None, featured_only: bool = False,
                         new_only: bool = False, vip_only: bool = False,
                         limit: int = 50, offset: int = 0, search: str = '',
                         sort_by: str = 'id_desc', include_hidden: bool = False) -> List[Dict]:
        """Get products with filtering and sorting"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                query = '''
                    SELECT p.*, c.name as category_name, c.name_ar as category_name_ar
                    FROM products p
                    LEFT JOIN categories c ON p.category_id = c.id
                    WHERE p.status = 'active'
                '''
                params = []
                
                if not include_hidden:
                    query += " AND p.is_hidden = 0"
                if category_id:
                    query += " AND p.category_id = ?"
                    params.append(category_id)
                if featured_only:
                    query += " AND p.is_featured = 1"
                if new_only:
                    query += " AND p.is_new = 1"
                if vip_only:
                    query += " AND p.is_vip = 1"
                if search:
                    query += " AND (p.name LIKE ? OR p.description LIKE ?)"
                    params.extend([f'%{search}%', f'%{search}%'])
                
                # Sorting
                sort_map = {
                    'id_desc': 'p.id DESC',
                    'id_asc': 'p.id ASC',
                    'price_asc': 'p.price ASC',
                    'price_desc': 'p.price DESC',
                    'name_asc': 'p.name ASC',
                    'name_desc': 'p.name DESC',
                    'popular': 'p.id DESC'
                }
                order_by = sort_map.get(sort_by, 'p.id DESC')
                query += f" ORDER BY {order_by} LIMIT ? OFFSET ?"
                params.extend([limit, offset])
                
                cursor.execute(query, params)
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting products: {e}")
            return []
    
    @staticmethod
    def get_product_count() -> int:
        """Get total product count"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) as count FROM products WHERE status = 'active'")
                return cursor.fetchone()['count']
        except Exception:
            return 0
    
    @staticmethod
    def update_stock(product_id: int, quantity_change: int) -> bool:
        """Update product stock (positive to add, negative to remove)"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE products SET stock = stock + ? WHERE id = ? AND (stock + ?) >= 0
                ''', (quantity_change, product_id, quantity_change))
                return cursor.rowcount > 0
        except Exception as e:
            logger.error(f"Error updating stock for {product_id}: {e}")
            return False
    
    @staticmethod
    def get_product_reviews(product_id: int) -> List[Dict]:
        """Get reviews for a product"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT r.*, u.full_name, u.username
                    FROM reviews r
                    JOIN users u ON r.user_id = u.id
                    WHERE r.product_id = ? AND r.is_visible = 1
                    ORDER BY r.created_at DESC
                    LIMIT 50
                ''', (product_id,))
                reviews = []
                for row in cursor.fetchall():
                    review = dict(row)
                    review['username'] = UserManager.mask_username(review['username'])
                    reviews.append(review)
                return reviews
        except Exception as e:
            logger.error(f"Error getting reviews for {product_id}: {e}")
            return []
    
    @staticmethod
    def get_average_rating(product_id: int) -> float:
        """Get average rating for a product"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT AVG(rating) as avg_rating, COUNT(*) as total
                    FROM reviews WHERE product_id = ? AND is_visible = 1
                ''', (product_id,))
                row = cursor.fetchone()
                if row and row['total'] > 0:
                    return round(row['avg_rating'], 1)
                return 0.0
        except Exception:
            return 0.0
    
    @staticmethod
    def add_review(product_id: int, user_id: int, rating: int, comment: str = '', 
                   order_id: int = None) -> bool:
        """Add a product review"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO reviews (product_id, user_id, order_id, rating, comment)
                    VALUES (?, ?, ?, ?, ?)
                ''', (product_id, user_id, order_id, rating, comment))
                return True
        except Exception as e:
            logger.error(f"Error adding review: {e}")
            return False
# ============================================================
# ORDER MANAGER
# ============================================================
class OrderManager:
    """Complete order management system"""
    
    @staticmethod
    def generate_order_number() -> str:
        """Generate unique order number"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_str = secrets.token_hex(3).upper()
        return f"ORD-{timestamp}-{random_str}"
    
    @staticmethod
    def create_order(user_id: int, items: List[Dict], coupon_code: str = None,
                     points_to_use: int = 0, payment_method: str = 'manual') -> Tuple[bool, str, Optional[Dict]]:
        """Create a new order"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Calculate totals
                total_amount = 0.0
                order_items = []
                
                for item in items:
                    product_id = item.get('product_id')
                    quantity = item.get('quantity', 1)
                    
                    cursor.execute("SELECT * FROM products WHERE id = ? AND status = 'active'", (product_id,))
                    product = cursor.fetchone()
                    
                    if not product:
                        return False, f"Product {product_id} not found", None
                    
                    if product['stock'] > 0 and product['stock'] < quantity:
                        return False, f"Insufficient stock for {product['name']}", None
                    
                    # Calculate price (use old_price if available for discount display)
                    unit_price = product['price']
                    if product['old_price'] and product['old_price'] > product['price']:
                        unit_price = product['price']
                    
                    item_total = unit_price * quantity
                    total_amount += item_total
                    
                    order_items.append({
                        'product_id': product_id,
                        'product_name': product['name'],
                        'quantity': quantity,
                        'unit_price': unit_price,
                        'total_price': item_total,
                        'delivery_type': product['delivery_type'],
                        'auto_delivery_data': product['auto_delivery_data']
                    })
                
                # Apply coupon discount
                discount_amount = 0.0
                if coupon_code:
                    coupon = CouponManager.validate_coupon(coupon_code, user_id, total_amount)
                    if coupon:
                        if coupon['type'] == 'percentage':
                            discount_amount = total_amount * (coupon['value'] / 100)
                        elif coupon['type'] == 'fixed':
                            discount_amount = coupon['value']
                        elif coupon['type'] == 'points':
                            points = int(coupon['value'])
                            UserManager.add_points(user_id, points, 'coupon_reward')
                        CouponManager.use_coupon(coupon['id'], user_id)
                
                # Apply points discount
                if points_to_use > 0:
                    cursor.execute("SELECT points FROM users WHERE id = ?", (user_id,))
                    user = cursor.fetchone()
                    if user and user['points'] >= points_to_use:
                        points_discount = points_to_use * 0.01  # 1 point = 0.01 currency
                        discount_amount += points_discount
                        UserManager.deduct_points(user_id, points_to_use, 'order_payment')
                    else:
                        return False, "Insufficient points", None
                
                final_amount = max(0, total_amount - discount_amount)
                order_number = OrderManager.generate_order_number()
                
                # Create order
                cursor.execute('''
                    INSERT INTO orders (order_number, user_id, total_amount, discount_amount,
                                       coupon_code, points_used, status, payment_method)
                    VALUES (?, ?, ?, ?, ?, ?, 'new', ?)
                ''', (order_number, user_id, final_amount, discount_amount,
                      coupon_code, points_to_use, payment_method))
                
                order_id = cursor.lastrowid
                
                # Add order items
                for item in order_items:
                    cursor.execute('''
                        INSERT INTO order_items (order_id, product_id, product_name,
                                                quantity, unit_price, total_price)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (order_id, item['product_id'], item['product_name'],
                          item['quantity'], item['unit_price'], item['total_price']))
                    
                    # Update stock
                    if item['delivery_type'] == 'auto':
                        cursor.execute('''
                            UPDATE products SET stock = stock - ? WHERE id = ? AND stock > 0
                        ''', (item['quantity'], item['product_id']))
                
                # Update user stats
                cursor.execute('''
                    UPDATE users SET total_orders = total_orders + 1,
                    total_spent = total_spent + ? WHERE id = ?
                ''', (final_amount, user_id))
                
                # Award points for purchase
                points_percent = float(db.get_setting('points_per_purchase_percent', '5'))
                earned_points = int(final_amount * points_percent / 100)
                if earned_points > 0:
                    UserManager.add_points(user_id, earned_points, 'purchase_reward', order_id)
                
                db.log_activity('order', 'order_created', f"Order {order_number} created", user_id)
                
                order_data = {
                    'order_id': order_id,
                    'order_number': order_number,
                    'total_amount': final_amount,
                    'items': order_items,
                    'auto_delivery': any(item['delivery_type'] == 'auto' and item['auto_delivery_data'] 
                                        for item in order_items)
                }
                
                return True, "Order created successfully", order_data
                
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            return False, str(e), None
    
    @staticmethod
    def get_order(order_id: int) -> Optional[Dict]:
        """Get order details"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT o.*, u.full_name, u.username, u.telegram_id
                    FROM orders o
                    JOIN users u ON o.user_id = u.id
                    WHERE o.id = ?
                ''', (order_id,))
                order = cursor.fetchone()
                if not order:
                    return None
                
                order_dict = dict(order)
                
                # Get order items
                cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
                order_dict['items'] = [dict(item) for item in cursor.fetchall()]
                
                return order_dict
        except Exception as e:
            logger.error(f"Error getting order {order_id}: {e}")
            return None
    
    @staticmethod
    def get_user_orders(user_id: int, limit: int = 50) -> List[Dict]:
        """Get orders for a specific user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM orders WHERE user_id = ?
                    ORDER BY id DESC LIMIT ?
                ''', (user_id, limit))
                orders = []
                for order in cursor.fetchall():
                    order_dict = dict(order)
                    cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order['id'],))
                    order_dict['items'] = [dict(item) for item in cursor.fetchall()]
                    orders.append(order_dict)
                return orders
        except Exception as e:
            logger.error(f"Error getting orders for user {user_id}: {e}")
            return []
    
    @staticmethod
    def get_all_orders(status: str = None, limit: int = 100, offset: int = 0) -> List[Dict]:
        """Get all orders with optional status filter"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                if status:
                    cursor.execute('''
                        SELECT o.*, u.full_name, u.username
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        WHERE o.status = ?
                        ORDER BY o.id DESC LIMIT ? OFFSET ?
                    ''', (status, limit, offset))
                else:
                    cursor.execute('''
                        SELECT o.*, u.full_name, u.username
                        FROM orders o
                        JOIN users u ON o.user_id = u.id
                        ORDER BY o.id DESC LIMIT ? OFFSET ?
                    ''', (limit, offset))
                
                orders = []
                for order in cursor.fetchall():
                    order_dict = dict(order)
                    order_dict['username'] = UserManager.mask_username(order_dict['username'])
                    cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order['id'],))
                    order_dict['items'] = [dict(item) for item in cursor.fetchall()]
                    orders.append(order_dict)
                return orders
        except Exception as e:
            logger.error(f"Error getting all orders: {e}")
            return []
    
    @staticmethod
    def update_order_status(order_id: int, status: str, admin_notes: str = '') -> bool:
        """Update order status"""
        valid_statuses = ['new', 'processing', 'completed', 'cancelled']
        if status not in valid_statuses:
            return False
        
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                update_data = {'status': status, 'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
                if status == 'completed':
                    update_data['completed_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                if admin_notes:
                    update_data['admin_notes'] = admin_notes
                
                set_clause = ', '.join([f"{k} = ?" for k in update_data.keys()])
                values = list(update_data.values()) + [order_id]
                cursor.execute(f"UPDATE orders SET {set_clause} WHERE id = ?", values)
                
                db.log_activity('order', f'order_{status}', f"Order {order_id} status updated to {status}")
                return True
        except Exception as e:
            logger.error(f"Error updating order {order_id}: {e}")
            return False
    
    @staticmethod
    def deliver_order_item(order_item_id: int, delivery_data: str = '') -> bool:
        """Mark an order item as delivered"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE order_items SET delivered = 1, delivery_data = ? WHERE id = ?
                ''', (delivery_data, order_item_id))
                return True
        except Exception as e:
            logger.error(f"Error delivering item {order_item_id}: {e}")
            return False
    
    @staticmethod
    def get_order_count(status: str = None) -> int:
        """Get total order count"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                if status:
                    cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status = ?", (status,))
                else:
                    cursor.execute("SELECT COUNT(*) as count FROM orders")
                return cursor.fetchone()['count']
        except Exception:
            return 0
    
    @staticmethod
    def get_total_sales() -> float:
        """Get total sales amount"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT SUM(total_amount) as total FROM orders WHERE status = 'completed'")
                row = cursor.fetchone()
                return row['total'] if row['total'] else 0.0
        except Exception:
            return 0.0

# ============================================================
# CART MANAGER
# ============================================================
class CartManager:
    """Shopping cart management"""
    
    @staticmethod
    def add_to_cart(user_id: int, product_id: int, quantity: int = 1) -> bool:
        """Add product to cart"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO cart (user_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id, product_id) 
                    DO UPDATE SET quantity = cart.quantity + ?, added_at = datetime('now', 'localtime')
                ''', (user_id, product_id, quantity, quantity))
                return True
        except Exception as e:
            logger.error(f"Error adding to cart: {e}")
            return False
    
    @staticmethod
    def remove_from_cart(user_id: int, product_id: int) -> bool:
        """Remove product from cart"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cart WHERE user_id = ? AND product_id = ?", 
                             (user_id, product_id))
                return True
        except Exception as e:
            logger.error(f"Error removing from cart: {e}")
            return False
    
    @staticmethod
    def update_cart_quantity(user_id: int, product_id: int, quantity: int) -> bool:
        """Update cart item quantity"""
        if quantity <= 0:
            return CartManager.remove_from_cart(user_id, product_id)
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE cart SET quantity = ? WHERE user_id = ? AND product_id = ?
                ''', (quantity, user_id, product_id))
                return True
        except Exception as e:
            logger.error(f"Error updating cart: {e}")
            return False
    
    @staticmethod
    def get_cart(user_id: int) -> List[Dict]:
        """Get user's cart with product details"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT c.*, p.name, p.price, p.old_price, p.image_url, p.stock, p.status
                    FROM cart c
                    JOIN products p ON c.product_id = p.id
                    WHERE c.user_id = ? AND p.status = 'active'
                ''', (user_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting cart: {e}")
            return []
    
    @staticmethod
    def get_cart_total(user_id: int) -> float:
        """Calculate cart total"""
        cart_items = CartManager.get_cart(user_id)
        total = 0.0
        for item in cart_items:
            price = item['old_price'] if item['old_price'] and item['old_price'] < item['price'] else item['price']
            total += price * item['quantity']
        return total
    
    @staticmethod
    def clear_cart(user_id: int) -> bool:
        """Clear user's cart"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
                return True
        except Exception as e:
            logger.error(f"Error clearing cart: {e}")
            return False
    
    @staticmethod
    def get_cart_count(user_id: int) -> int:
        """Get number of items in cart"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) as count FROM cart WHERE user_id = ?", (user_id,))
                return cursor.fetchone()['count']
        except Exception:
            return 0

# ============================================================
# COUPON MANAGER
# ============================================================
class CouponManager:
    """Complete coupon management system"""
    
    @staticmethod
    def create_coupon(code: str, coupon_type: str, value: float, max_uses: int = 0,
                      min_purchase: float = 0.0, expires_at: str = None, 
                      created_by: int = None) -> Tuple[bool, str, Optional[int]]:
        """Create a new coupon"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Check if code exists
                cursor.execute("SELECT id FROM coupons WHERE code = ?", (code,))
                if cursor.fetchone():
                    return False, "Coupon code already exists", None
                
                cursor.execute('''
                    INSERT INTO coupons (code, type, value, max_uses, min_purchase, expires_at, created_by)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (code.upper(), coupon_type, value, max_uses, min_purchase, expires_at, created_by))
                
                coupon_id = cursor.lastrowid
                return True, "Coupon created successfully", coupon_id
        except Exception as e:
            logger.error(f"Error creating coupon: {e}")
            return False, str(e), None
    
    @staticmethod
    def validate_coupon(code: str, user_id: int, purchase_amount: float = 0.0) -> Optional[Dict]:
        """Validate a coupon for use"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM coupons 
                    WHERE code = ? AND is_active = 1
                ''', (code.upper(),))
                coupon = cursor.fetchone()
                
                if not coupon:
                    return None
                
                # Check expiration
                if coupon['expires_at']:
                    expires = datetime.strptime(coupon['expires_at'], '%Y-%m-%d %H:%M:%S')
                    if datetime.now() > expires:
                        return None
                
                # Check max uses
                if coupon['max_uses'] > 0 and coupon['used_count'] >= coupon['max_uses']:
                    return None
                
                # Check minimum purchase
                if purchase_amount < coupon['min_purchase']:
                    return None
                
                return dict(coupon)
        except Exception as e:
            logger.error(f"Error validating coupon: {e}")
            return None
    
    @staticmethod
    def use_coupon(coupon_id: int, user_id: int) -> bool:
        """Mark coupon as used"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE coupons SET used_count = used_count + 1 WHERE id = ?
                ''', (coupon_id,))
                return True
        except Exception as e:
            logger.error(f"Error using coupon: {e}")
            return False
    
    @staticmethod
    def delete_coupon(coupon_id: int) -> bool:
        """Delete a coupon"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM coupons WHERE id = ?", (coupon_id,))
                return True
        except Exception as e:
            logger.error(f"Error deleting coupon: {e}")
            return False
    
    @staticmethod
    def toggle_coupon(coupon_id: int) -> bool:
        """Toggle coupon active status"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE coupons SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END
                    WHERE id = ?
                ''', (coupon_id,))
                return True
        except Exception as e:
            logger.error(f"Error toggling coupon: {e}")
            return False
    
    @staticmethod
    def get_all_coupons() -> List[Dict]:
        """Get all coupons"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM coupons ORDER BY id DESC")
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting coupons: {e}")
            return []
    
    @staticmethod
    def get_coupon_by_code(code: str) -> Optional[Dict]:
        """Get coupon by code"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM coupons WHERE code = ?", (code.upper(),))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting coupon: {e}")
            return None

# ============================================================
# REWARDS MANAGER
# ============================================================
class RewardsManager:
    """Complete rewards and points system"""
    
    @staticmethod
    def claim_daily_reward(user_id: int) -> Tuple[bool, str, int]:
        """Claim daily reward points"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Check if already claimed today
                today = datetime.now().strftime('%Y-%m-%d')
                cursor.execute('''
                    SELECT * FROM daily_rewards 
                    WHERE user_id = ? AND date(claimed_at) = ?
                ''', (user_id, today))
                
                if cursor.fetchone():
                    return False, "Daily reward already claimed today", 0
                
                # Get reward amount
                reward_points = int(db.get_setting('points_daily_reward', '10'))
                
                # Add points
                cursor.execute('''
                    INSERT INTO daily_rewards (user_id, reward_points)
                    VALUES (?, ?)
                ''', (user_id, reward_points))
                
                UserManager.add_points(user_id, reward_points, 'daily_reward')
                
                return True, f"Claimed {reward_points} points", reward_points
        except Exception as e:
            logger.error(f"Error claiming daily reward: {e}")
            return False, str(e), 0
    
    @staticmethod
    def get_daily_reward_status(user_id: int) -> Dict:
        """Get daily reward status"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                today = datetime.now().strftime('%Y-%m-%d')
                cursor.execute('''
                    SELECT * FROM daily_rewards 
                    WHERE user_id = ? AND date(claimed_at) = ?
                ''', (user_id, today))
                claimed = cursor.fetchone() is not None
                
                # Calculate time until next reward
                next_reward = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                seconds_until = int((next_reward - datetime.now()).total_seconds())
                
                return {
                    'claimed_today': claimed,
                    'reward_amount': int(db.get_setting('points_daily_reward', '10')),
                    'seconds_until_next': max(0, seconds_until)
                }
        except Exception as e:
            logger.error(f"Error getting daily reward status: {e}")
            return {'claimed_today': True, 'reward_amount': 0, 'seconds_until_next': 86400}
    
    @staticmethod
    def spin_wheel(user_id: int) -> Tuple[bool, str, Dict]:
        """Spin the wheel of fortune"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Check spin limit (3 spins per day)
                today = datetime.now().strftime('%Y-%m-%d')
                cursor.execute('''
                    SELECT COUNT(*) as count FROM wheel_spins 
                    WHERE user_id = ? AND date(spin_date) = ?
                ''', (user_id, today))
                spin_count = cursor.fetchone()['count']
                
                max_spins = 3
                if spin_count >= max_spins:
                    return False, "Maximum spins reached for today", {}
                
                # Get active prizes
                cursor.execute("SELECT * FROM wheel_prizes WHERE is_active = 1")
                prizes = cursor.fetchall()
                
                if not prizes:
                    return False, "No prizes available", {}
                
                # Weighted random selection
                total_probability = sum(p['probability'] for p in prizes)
                random_num = secrets.randbelow(int(total_probability * 10)) / 10
                
                cumulative = 0
                selected_prize = prizes[0]
                for prize in prizes:
                    cumulative += prize['probability']
                    if random_num <= cumulative:
                        selected_prize = prize
                        break
                
                # Record spin
                cursor.execute('''
                    INSERT INTO wheel_spins (user_id, prize_name, prize_value)
                    VALUES (?, ?, ?)
                ''', (user_id, selected_prize['name'], selected_prize['value']))
                
                # Award prize if not "Try Again"
                if selected_prize['value'] > 0:
                    UserManager.add_points(user_id, selected_prize['value'], 'wheel_spin')
                
                result = {
                    'prize_name': selected_prize['name'],
                    'prize_value': selected_prize['value'],
                    'spins_remaining': max_spins - spin_count - 1
                }
                
                return True, f"Won: {selected_prize['name']}", result
                
        except Exception as e:
            logger.error(f"Error spinning wheel: {e}")
            return False, str(e), {}
    
    @staticmethod
    def get_wheel_spins_today(user_id: int) -> int:
        """Get number of spins used today"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                today = datetime.now().strftime('%Y-%m-%d')
                cursor.execute('''
                    SELECT COUNT(*) as count FROM wheel_spins 
                    WHERE user_id = ? AND date(spin_date) = ?
                ''', (user_id, today))
                return cursor.fetchone()['count']
        except Exception:
            return 0
    
    @staticmethod
    def get_points_history(user_id: int, limit: int = 50) -> List[Dict]:
        """Get user's points history"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM points_history 
                    WHERE user_id = ? 
                    ORDER BY id DESC LIMIT ?
                ''', (user_id, limit))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting points history: {e}")
            return []
    
    @staticmethod
    def get_referral_info(user_id: int) -> Dict:
        """Get user's referral information"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Get user's referral code
                cursor.execute("SELECT referral_code, referral_count FROM users WHERE id = ?", (user_id,))
                user = cursor.fetchone()
                
                if not user:
                    return {'referral_code': '', 'referral_count': 0, 'referred_users': []}
                
                # Get referred users
                cursor.execute('''
                    SELECT r.*, u.full_name, u.username, u.created_at
                    FROM referrals r
                    JOIN users u ON r.referred_id = u.id
                    WHERE r.referrer_id = ?
                    ORDER BY r.created_at DESC
                    LIMIT 50
                ''', (user_id,))
                
                referred_users = []
                for row in cursor.fetchall():
                    ref_user = dict(row)
                    ref_user['username'] = UserManager.mask_username(ref_user['username'])
                    referred_users.append(ref_user)
                
                return {
                    'referral_code': user['referral_code'],
                    'referral_count': user['referral_count'],
                    'referred_users': referred_users,
                    'referral_reward': int(db.get_setting('points_referral_reward', '25'))
                }
        except Exception as e:
            logger.error(f"Error getting referral info: {e}")
            return {'referral_code': '', 'referral_count': 0, 'referred_users': []}
    
    @staticmethod
    def check_mission_progress(user_id: int, action: str) -> bool:
        """Check and update mission progress"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                # Find active missions matching this action
                cursor.execute('''
                    SELECT * FROM missions WHERE required_action = ? AND is_active = 1
                ''', (action,))
                missions = cursor.fetchall()
                
                for mission in missions:
                    # Check if already completed
                    cursor.execute('''
                        SELECT * FROM mission_progress 
                        WHERE user_id = ? AND mission_id = ? AND completed = 0
                    ''', (user_id, mission['id']))
                    progress = cursor.fetchone()
                    
                    if progress:
                        new_count = progress['current_count'] + 1
                        if new_count >= mission['required_count']:
                            # Mission completed
                            cursor.execute('''
                                UPDATE mission_progress 
                                SET current_count = ?, completed = 1, completed_at = datetime('now', 'localtime')
                                WHERE id = ?
                            ''', (new_count, progress['id']))
                            
                            # Award points
                            if mission['points_reward'] > 0:
                                UserManager.add_points(user_id, mission['points_reward'], 
                                                      f'mission_{mission["id"]}')
                        else:
                            cursor.execute('''
                                UPDATE mission_progress SET current_count = ? WHERE id = ?
                            ''', (new_count, progress['id']))
                    else:
                        # Create new progress entry
                        cursor.execute('''
                            INSERT INTO mission_progress (user_id, mission_id, current_count)
                            VALUES (?, ?, 1)
                        ''', (user_id, mission['id']))
                
                return True
        except Exception as e:
            logger.error(f"Error checking mission progress: {e}")
            return False
# ============================================================
# CATEGORY MANAGER
# ============================================================
class CategoryManager:
    """Complete category management system"""
    
    @staticmethod
    def add_category(name: str, name_ar: str = '', description: str = '', 
                     image_url: str = '', sort_order: int = 0) -> Tuple[bool, str, Optional[int]]:
        """Add a new category"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO categories (name, name_ar, description, image_url, sort_order)
                    VALUES (?, ?, ?, ?, ?)
                ''', (name, name_ar, description, image_url, sort_order))
                cat_id = cursor.lastrowid
                db.log_activity('category', 'category_added', f"Category '{name}' added")
                return True, "Category added successfully", cat_id
        except Exception as e:
            logger.error(f"Error adding category: {e}")
            return False, str(e), None
    
    @staticmethod
    def update_category(category_id: int, **kwargs) -> bool:
        """Update category fields"""
        allowed = ['name', 'name_ar', 'description', 'image_url', 'sort_order', 'is_visible', 'is_active']
        update_data = {k: v for k, v in kwargs.items() if k in allowed}
        if not update_data:
            return False
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                set_clause = ', '.join([f"{k} = ?" for k in update_data.keys()])
                values = list(update_data.values()) + [category_id]
                cursor.execute(f"UPDATE categories SET {set_clause} WHERE id = ?", values)
                return True
        except Exception as e:
            logger.error(f"Error updating category {category_id}: {e}")
            return False
    
    @staticmethod
    def delete_category(category_id: int) -> bool:
        """Delete a category"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE products SET category_id = NULL WHERE category_id = ?", (category_id,))
                cursor.execute("DELETE FROM categories WHERE id = ?", (category_id,))
                return True
        except Exception as e:
            logger.error(f"Error deleting category {category_id}: {e}")
            return False
    
    @staticmethod
    def get_all_categories(include_hidden: bool = False) -> List[Dict]:
        """Get all categories"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                if include_hidden:
                    cursor.execute("SELECT * FROM categories ORDER BY sort_order ASC, id ASC")
                else:
                    cursor.execute("SELECT * FROM categories WHERE is_visible = 1 AND is_active = 1 ORDER BY sort_order ASC, id ASC")
                categories = []
                for row in cursor.fetchall():
                    cat = dict(row)
                    cursor.execute("SELECT COUNT(*) as count FROM products WHERE category_id = ? AND status = 'active'", (row['id'],))
                    cat['product_count'] = cursor.fetchone()['count']
                    categories.append(cat)
                return categories
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return []
    
    @staticmethod
    def get_category(category_id: int) -> Optional[Dict]:
        """Get single category"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM categories WHERE id = ?", (category_id,))
                row = cursor.fetchone()
                return dict(row) if row else None
        except Exception as e:
            logger.error(f"Error getting category {category_id}: {e}")
            return None

# ============================================================
# SUPPORT MANAGER
# ============================================================
class SupportManager:
    """Complete support ticket system"""
    
    @staticmethod
    def create_ticket(user_id: int, subject: str, message: str) -> Tuple[bool, str, Optional[int]]:
        """Create a new support ticket"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO support_tickets (user_id, subject, message)
                    VALUES (?, ?, ?)
                ''', (user_id, subject, message))
                ticket_id = cursor.lastrowid
                
                cursor.execute('''
                    INSERT INTO support_messages (ticket_id, sender_type, sender_id, message)
                    VALUES (?, 'user', ?, ?)
                ''', (ticket_id, user_id, message))
                
                db.log_activity('support', 'ticket_created', f"Ticket {ticket_id} created by user {user_id}", user_id)
                return True, "Ticket created successfully", ticket_id
        except Exception as e:
            logger.error(f"Error creating ticket: {e}")
            return False, str(e), None
    
    @staticmethod
    def add_message(ticket_id: int, sender_type: str, sender_id: int, message: str) -> bool:
        """Add message to a ticket"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO support_messages (ticket_id, sender_type, sender_id, message)
                    VALUES (?, ?, ?, ?)
                ''', (ticket_id, sender_type, sender_id, message))
                cursor.execute('''
                    UPDATE support_tickets SET updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                ''', (ticket_id,))
                return True
        except Exception as e:
            logger.error(f"Error adding message to ticket {ticket_id}: {e}")
            return False
    
    @staticmethod
    def close_ticket(ticket_id: int, admin_id: int = None) -> bool:
        """Close a support ticket"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE support_tickets 
                    SET status = 'closed', closed_at = datetime('now', 'localtime'),
                        responded_by = COALESCE(?, responded_by)
                    WHERE id = ?
                ''', (admin_id, ticket_id))
                return True
        except Exception as e:
            logger.error(f"Error closing ticket {ticket_id}: {e}")
            return False
    
    @staticmethod
    def get_ticket(ticket_id: int) -> Optional[Dict]:
        """Get ticket with messages"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT t.*, u.full_name, u.username, u.telegram_id
                    FROM support_tickets t
                    JOIN users u ON t.user_id = u.id
                    WHERE t.id = ?
                ''', (ticket_id,))
                ticket = cursor.fetchone()
                if not ticket:
                    return None
                
                ticket_dict = dict(ticket)
                cursor.execute('''
                    SELECT * FROM support_messages 
                    WHERE ticket_id = ? ORDER BY created_at ASC
                ''', (ticket_id,))
                ticket_dict['messages'] = [dict(msg) for msg in cursor.fetchall()]
                return ticket_dict
        except Exception as e:
            logger.error(f"Error getting ticket {ticket_id}: {e}")
            return None
    
    @staticmethod
    def get_user_tickets(user_id: int) -> List[Dict]:
        """Get all tickets for a user"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM support_tickets 
                    WHERE user_id = ? 
                    ORDER BY updated_at DESC
                    LIMIT 50
                ''', (user_id,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error getting tickets for user {user_id}: {e}")
            return []
    
    @staticmethod
    def get_all_tickets(status: str = None, limit: int = 100, offset: int = 0) -> List[Dict]:
        """Get all support tickets"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                if status:
                    cursor.execute('''
                        SELECT t.*, u.full_name, u.username
                        FROM support_tickets t
                        JOIN users u ON t.user_id = u.id
                        WHERE t.status = ?
                        ORDER BY t.updated_at DESC
                        LIMIT ? OFFSET ?
                    ''', (status, limit, offset))
                else:
                    cursor.execute('''
                        SELECT t.*, u.full_name, u.username
                        FROM support_tickets t
                        JOIN users u ON t.user_id = u.id
                        ORDER BY t.updated_at DESC
                        LIMIT ? OFFSET ?
                    ''', (limit, offset))
                tickets = []
                for row in cursor.fetchall():
                    ticket = dict(row)
                    ticket['username'] = UserManager.mask_username(ticket['username'])
                    tickets.append(ticket)
                return tickets
        except Exception as e:
            logger.error(f"Error getting all tickets: {e}")
            return []
    
    @staticmethod
    def respond_to_ticket(ticket_id: int, admin_id: int, message: str) -> bool:
        """Admin responds to a ticket"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE support_tickets 
                    SET status = 'in_progress', admin_response = ?, responded_by = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                ''', (message, admin_id, ticket_id))
                
                cursor.execute('''
                    INSERT INTO support_messages (ticket_id, sender_type, sender_id, message)
                    VALUES (?, 'admin', ?, ?)
                ''', (ticket_id, admin_id, message))
                return True
        except Exception as e:
            logger.error(f"Error responding to ticket {ticket_id}: {e}")
            return False

# ============================================================
# NOTIFICATION MANAGER
# ============================================================
class NotificationManager:
    """Centralized notification system for admin alerts"""
    
    def __init__(self):
        self.bot = None  # Will be set after bot initialization
    
    def set_bot(self, bot_instance):
        """Set the bot instance for sending notifications"""
        self.bot = bot_instance
    
    def send_admin_notification(self, message: str, group_id: int = None):
        """Send notification to admin group"""
        try:
            target_id = group_id or ADMIN_GROUP_ID
            if self.bot and target_id:
                self.bot.send_message(target_id, message, parse_mode='HTML')
                logger.info(f"Admin notification sent to {target_id}")
        except Exception as e:
            logger.error(f"Error sending admin notification: {e}")
    
    def notify_new_user(self, user_data: Dict):
        """Notify admin about new user registration"""
        try:
            message = f"""
<b>New User Registered</b>

Name: {user_data.get('full_name', 'N/A')}
Username: @{user_data.get('username', 'N/A')}
User ID: {user_data.get('id', 'N/A')}
Telegram ID: {user_data.get('telegram_id', 'N/A')}
Date: {user_data.get('created_at', 'N/A')}
Language: {user_data.get('language', 'ar')}
Referral Code: {user_data.get('referral_code', 'N/A')}

Total Users: {UserManager.get_user_count()}
            """
            self.send_admin_notification(message.strip())
        except Exception as e:
            logger.error(f"Error in notify_new_user: {e}")
    
    def notify_new_order(self, order_data: Dict):
        """Notify admin about new order"""
        try:
            items_text = ""
            for item in order_data.get('items', []):
                items_text += f"- {item['product_name']} x{item['quantity']} = {item['total_price']:.2f}\n"
            
            message = f"""
<b>New Order Received</b>

Order Number: {order_data.get('order_number', 'N/A')}
Total Amount: {order_data.get('total_amount', 0):.2f} {STORE_CURRENCY}

Items:
{items_text}
Status: New
            """
            self.send_admin_notification(message.strip())
        except Exception as e:
            logger.error(f"Error in notify_new_order: {e}")
    
    def notify_new_ticket(self, ticket_data: Dict):
        """Notify admin about new support ticket"""
        try:
            message = f"""
<b>New Support Ticket</b>

Ticket ID: {ticket_data.get('id', 'N/A')}
From: {ticket_data.get('full_name', 'N/A')}
Subject: {ticket_data.get('subject', 'N/A')}
Message: {ticket_data.get('message', 'N/A')[:200]}
            """
            self.send_admin_notification(message.strip())
        except Exception as e:
            logger.error(f"Error in notify_new_ticket: {e}")
    
    def notify_error(self, error_msg: str, context: str = ''):
        """Notify admin about system error"""
        try:
            message = f"""
<b>System Error</b>

Context: {context}
Error: {error_msg[:500]}
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            """
            self.send_admin_notification(message.strip())
        except Exception as e:
            logger.error(f"Error in notify_error: {e}")
    
    def notify_payment_proof(self, order_id: int, user_data: Dict):
        """Notify admin about payment proof submission"""
        try:
            message = f"""
<b>Payment Proof Submitted</b>

Order ID: {order_id}
User: {user_data.get('full_name', 'N/A')}
Username: @{user_data.get('username', 'N/A')}
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Please review the payment proof in the admin panel.
            """
            self.send_admin_notification(message.strip())
        except Exception as e:
            logger.error(f"Error in notify_payment_proof: {e}")

# Global notification instance
notifier = NotificationManager()

# ============================================================
# SETTINGS MANAGER
# ============================================================
class SettingsManager:
    """System settings management"""
    
    @staticmethod
    def get_all_settings() -> Dict[str, str]:
        """Get all system settings"""
        return db.get_all_settings()
    
    @staticmethod
    def get_setting(key: str, default: str = '') -> str:
        """Get a specific setting"""
        return db.get_setting(key, default)
    
    @staticmethod
    def update_setting(key: str, value: str) -> bool:
        """Update a setting"""
        result = db.set_setting(key, value)
        if result:
            db.log_activity('settings', 'setting_updated', f"Setting '{key}' updated to '{value}'")
        return result
    
    @staticmethod
    def get_bool_setting(key: str, default: bool = False) -> bool:
        """Get a boolean setting"""
        value = db.get_setting(key, str(default).lower())
        return value.lower() in ('true', '1', 'yes', 'on')
    
    @staticmethod
    def get_store_info() -> Dict:
        """Get store information"""
        return {
            'name': db.get_setting('store_name', STORE_NAME),
            'description': db.get_setting('store_description', STORE_DESCRIPTION),
            'currency': db.get_setting('store_currency', STORE_CURRENCY),
            'logo_url': db.get_setting('store_logo_url', ''),
            'banner_url': db.get_setting('store_banner_url', ''),
        }
    
    @staticmethod
    def get_feature_toggles() -> Dict[str, bool]:
        """Get all feature toggles"""
        return {
            'points_enabled': SettingsManager.get_bool_setting('points_enabled', True),
            'registration_enabled': SettingsManager.get_bool_setting('registration_enabled', True),
            'force_subscribe': SettingsManager.get_bool_setting('force_subscribe', False),
            'coupons_enabled': SettingsManager.get_bool_setting('coupons_enabled', True),
            'wheel_enabled': SettingsManager.get_bool_setting('wheel_enabled', True),
            'daily_reward_enabled': SettingsManager.get_bool_setting('daily_reward_enabled', True),
            'referral_enabled': SettingsManager.get_bool_setting('referral_enabled', True),
            'reviews_enabled': SettingsManager.get_bool_setting('reviews_enabled', True),
            'maintenance_mode': SettingsManager.get_bool_setting('maintenance_mode', False),
        }
    
    @staticmethod
    def get_theme_colors() -> Dict[str, str]:
        """Get theme color settings"""
        return {
            'primary': db.get_setting('primary_color', '#6C5CE7'),
            'secondary': db.get_setting('secondary_color', '#A29BFE'),
            'accent': db.get_setting('accent_color', '#FD79A8'),
            'bg': db.get_setting('bg_color', '#0F0F1A'),
            'surface': db.get_setting('surface_color', '#1A1A2E'),
            'text': db.get_setting('text_color', '#FFFFFF'),
            'text_secondary': db.get_setting('text_secondary_color', '#B0B0C0'),
        }
    
    @staticmethod
    def get_payment_methods() -> List[Dict]:
        """Get active payment methods"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM payment_methods 
                    WHERE is_active = 1 
                    ORDER BY sort_order ASC
                ''')
                return [dict(row) for row in cursor.fetchall()]
        except Exception:
            return []
    
    @staticmethod
    def get_forced_channels() -> List[Dict]:
        """Get forced subscription channels"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM forced_channels WHERE is_active = 1")
                return [dict(row) for row in cursor.fetchall()]
        except Exception:
            return []
    
    @staticmethod
    def get_navigation_menu(language: str = 'en') -> List[Dict]:
        """Get navigation menu items"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM navigation_menu 
                    WHERE is_visible = 1 
                    ORDER BY sort_order ASC
                ''')
                items = []
                for row in cursor.fetchall():
                    item = dict(row)
                    item['label'] = item['label_ar'] if language == 'ar' else item['label_en']
                    items.append(item)
                return items
        except Exception:
            return []
    
    @staticmethod
    def get_system_stats() -> Dict:
        """Get system statistics for admin dashboard"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                
                stats = {}
                
                # User stats
                cursor.execute("SELECT COUNT(*) as count FROM users")
                stats['total_users'] = cursor.fetchone()['count']
                
                cursor.execute("SELECT COUNT(*) as count FROM users WHERE date(created_at) = date('now')")
                stats['new_users_today'] = cursor.fetchone()['count']
                
                cursor.execute("SELECT COUNT(*) as count FROM users WHERE date(last_activity) = date('now')")
                stats['active_users_today'] = cursor.fetchone()['count']
                
                # Order stats
                cursor.execute("SELECT COUNT(*) as count FROM orders")
                stats['total_orders'] = cursor.fetchone()['count']
                
                cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'new'")
                stats['pending_orders'] = cursor.fetchone()['count']
                
                cursor.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'completed'")
                stats['completed_orders'] = cursor.fetchone()['count']
                
                cursor.execute("SELECT COUNT(*) as count FROM orders WHERE date(created_at) = date('now')")
                stats['orders_today'] = cursor.fetchone()['count']
                
                # Sales stats
                cursor.execute("SELECT COALESCE(SUM(total_amount), 0) as total FROM orders WHERE status = 'completed'")
                stats['total_sales'] = cursor.fetchone()['total']
                
                cursor.execute("SELECT COALESCE(SUM(total_amount), 0) as total FROM orders WHERE status = 'completed' AND date(completed_at) = date('now')")
                stats['sales_today'] = cursor.fetchone()['total']
                
                # Product stats
                cursor.execute("SELECT COUNT(*) as count FROM products WHERE status = 'active'")
                stats['total_products'] = cursor.fetchone()['count']
                
                # Points stats
                cursor.execute("SELECT COALESCE(SUM(points), 0) as total FROM users")
                stats['total_points_distributed'] = cursor.fetchone()['total']
                
                # Referral stats
                cursor.execute("SELECT COUNT(*) as count FROM referrals")
                stats['total_referrals'] = cursor.fetchone()['count']
                
                # Support stats
                cursor.execute("SELECT COUNT(*) as count FROM support_tickets WHERE status = 'open'")
                stats['open_tickets'] = cursor.fetchone()['count']
                
                # Get most sold products
                cursor.execute('''
                    SELECT oi.product_name, COUNT(oi.id) as order_count, SUM(oi.total_price) as total_revenue
                    FROM order_items oi
                    JOIN orders o ON oi.order_id = o.id
                    WHERE o.status = 'completed'
                    GROUP BY oi.product_id
                    ORDER BY order_count DESC
                    LIMIT 5
                ''')
                stats['top_products'] = [dict(row) for row in cursor.fetchall()]
                
                return stats
        except Exception as e:
            logger.error(f"Error getting system stats: {e}")
            return {}
    
    @staticmethod
    def get_recent_activity(limit: int = 20) -> List[Dict]:
        """Get recent system activity"""
        try:
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM system_logs 
                    ORDER BY id DESC LIMIT ?
                ''', (limit,))
                return [dict(row) for row in cursor.fetchall()]
        except Exception:
            return []
# ============================================================
# FLASK WEB APPLICATION
# ============================================================
flask_app = Flask(__name__)
flask_app.secret_key = WEB_SECRET_KEY
flask_app.config['SESSION_TYPE'] = 'filesystem'
flask_app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
flask_app.wsgi_app = ProxyFix(flask_app.wsgi_app, x_for=1, x_proto=1)
CORS(flask_app)

# ============================================================
# CSS STYLES (Global)
# ============================================================
GLOBAL_CSS = """
:root {
    --primary: #6C5CE7;
    --primary-dark: #5A4BD1;
    --secondary: #A29BFE;
    --accent: #FD79A8;
    --accent-dark: #E8558D;
    --bg: #0F0F1A;
    --bg-light: #1A1A2E;
    --surface: #1E1E35;
    --surface-hover: #282845;
    --card: #1A1A2E;
    --card-border: #2A2A45;
    --text: #FFFFFF;
    --text-secondary: #B0B0C0;
    --text-muted: #707088;
    --success: #00E676;
    --warning: #FFD740;
    --error: #FF5252;
    --info: #448AFF;
    --gradient-1: linear-gradient(135deg, #6C5CE7 0%, #A29BFE 100%);
    --gradient-2: linear-gradient(135deg, #FD79A8 0%, #E8558D 100%);
    --gradient-3: linear-gradient(135deg, #6C5CE7 0%, #FD79A8 100%);
    --gradient-dark: linear-gradient(135deg, #0F0F1A 0%, #1A1A2E 100%);
    --radius-sm: 8px;
    --radius: 12px;
    --radius-lg: 16px;
    --radius-xl: 24px;
    --radius-full: 50%;
    --shadow-sm: 0 2px 8px rgba(0,0,0,0.2);
    --shadow: 0 4px 16px rgba(0,0,0,0.3);
    --shadow-lg: 0 8px 32px rgba(0,0,0,0.4);
    --shadow-glow: 0 0 20px rgba(108,92,231,0.3);
    --transition-fast: 0.15s ease;
    --transition: 0.3s ease;
    --transition-slow: 0.5s ease;
    --font-xs: 0.75rem;
    --font-sm: 0.875rem;
    --font-base: 1rem;
    --font-lg: 1.125rem;
    --font-xl: 1.25rem;
    --font-2xl: 1.5rem;
    --font-3xl: 2rem;
    --font-4xl: 2.5rem;
}

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Segoe UI', 'Inter', system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    overflow-x: hidden;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    min-height: 100vh;
}

#app {
    min-height: 100vh;
    display: flex;
    flex-direction: column;
}

/* Scrollbar */
::-webkit-scrollbar {
    width: 6px;
}
::-webkit-scrollbar-track {
    background: var(--bg);
}
::-webkit-scrollbar-thumb {
    background: var(--primary);
    border-radius: 3px;
}

/* Splash Screen */
.splash-screen {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: var(--bg);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    z-index: 9999;
    transition: opacity 0.5s ease, visibility 0.5s ease;
}
.splash-screen.hidden {
    opacity: 0;
    visibility: hidden;
}
.splash-logo {
    width: 80px;
    height: 80px;
    background: var(--gradient-1);
    border-radius: var(--radius-xl);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 2rem;
    font-weight: 700;
    color: white;
    animation: splashPulse 1.5s ease-in-out infinite;
    margin-bottom: 20px;
    box-shadow: var(--shadow-glow);
}
.splash-title {
    font-size: var(--font-2xl);
    font-weight: 700;
    background: var(--gradient-1);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}
.splash-loader {
    width: 40px;
    height: 3px;
    background: var(--surface);
    border-radius: 2px;
    margin-top: 15px;
    overflow: hidden;
}
.splash-loader-bar {
    width: 40%;
    height: 100%;
    background: var(--gradient-1);
    border-radius: 2px;
    animation: splashLoading 1.2s ease-in-out infinite;
}

@keyframes splashPulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.05); }
}
@keyframes splashLoading {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(350%); }
}

/* Container */
.container {
    width: 100%;
    max-width: 600px;
    margin: 0 auto;
    padding: 0 16px;
}

/* Page */
.page {
    display: none;
    flex: 1;
    animation: fadeInUp 0.4s ease;
}
.page.active {
    display: block;
}

@keyframes fadeInUp {
    from { opacity: 0; transform: translateY(20px); }
    to { opacity: 1; transform: translateY(0); }
}
@keyframes fadeIn {
    from { opacity: 0; }
    to { opacity: 1; }
}

/* Header */
.header {
    background: var(--surface);
    padding: 16px;
    position: sticky;
    top: 0;
    z-index: 100;
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--card-border);
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.header-title {
    font-size: var(--font-lg);
    font-weight: 700;
}
.header-back {
    width: 40px;
    height: 40px;
    border-radius: var(--radius-full);
    background: var(--bg-light);
    border: none;
    color: var(--text);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.2rem;
    transition: background var(--transition-fast);
}
.header-back:hover {
    background: var(--surface-hover);
}

/* Buttons */
.btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 12px 24px;
    border-radius: var(--radius);
    font-size: var(--font-base);
    font-weight: 600;
    border: none;
    cursor: pointer;
    transition: all var(--transition-fast);
    text-decoration: none;
    white-space: nowrap;
}
.btn-primary {
    background: var(--gradient-1);
    color: white;
    box-shadow: var(--shadow);
}
.btn-primary:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-lg);
}
.btn-primary:active {
    transform: translateY(0);
}
.btn-secondary {
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--card-border);
}
.btn-secondary:hover {
    background: var(--surface-hover);
}
.btn-accent {
    background: var(--gradient-2);
    color: white;
}
.btn-outline {
    background: transparent;
    border: 2px solid var(--primary);
    color: var(--primary);
}
.btn-block {
    width: 100%;
}
.btn-sm {
    padding: 8px 16px;
    font-size: var(--font-sm);
}
.btn-lg {
    padding: 16px 32px;
    font-size: var(--font-lg);
}
.btn-icon {
    width: 40px;
    height: 40px;
    padding: 0;
    border-radius: var(--radius-full);
}

/* Forms */
.form-group {
    margin-bottom: 16px;
}
.form-label {
    display: block;
    font-size: var(--font-sm);
    font-weight: 600;
    color: var(--text-secondary);
    margin-bottom: 6px;
}
.form-input {
    width: 100%;
    padding: 12px 16px;
    background: var(--bg-light);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    color: var(--text);
    font-size: var(--font-base);
    transition: border-color var(--transition-fast);
    outline: none;
}
.form-input:focus {
    border-color: var(--primary);
    box-shadow: 0 0 0 3px rgba(108,92,231,0.15);
}
.form-input::placeholder {
    color: var(--text-muted);
}
.form-select {
    width: 100%;
    padding: 12px 16px;
    background: var(--bg-light);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    color: var(--text);
    font-size: var(--font-base);
    outline: none;
    cursor: pointer;
    appearance: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='%23B0B0C0' viewBox='0 0 16 16'%3E%3Cpath d='M8 11L3 6h10z'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 16px center;
}
.form-error {
    color: var(--error);
    font-size: var(--font-xs);
    margin-top: 4px;
}

/* Cards */
.card {
    background: var(--card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-lg);
    padding: 20px;
    transition: all var(--transition);
    overflow: hidden;
}
.card:hover {
    border-color: var(--primary);
    box-shadow: var(--shadow);
}
.card-glass {
    background: rgba(30, 30, 53, 0.8);
    backdrop-filter: blur(10px);
    border: 1px solid rgba(255,255,255,0.1);
}

/* Product Card */
.product-card {
    background: var(--card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-lg);
    overflow: hidden;
    cursor: pointer;
    transition: all var(--transition);
    position: relative;
}
.product-card:hover {
    transform: translateY(-4px);
    box-shadow: var(--shadow-lg);
    border-color: var(--primary);
}
.product-image {
    width: 100%;
    height: 180px;
    background: var(--surface);
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    position: relative;
}
.product-image img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}
.product-image-placeholder {
    width: 60px;
    height: 60px;
    background: var(--gradient-1);
    border-radius: var(--radius);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.5rem;
    font-weight: 700;
    color: white;
}
.product-badge {
    position: absolute;
    top: 12px;
    left: 12px;
    padding: 4px 12px;
    border-radius: 20px;
    font-size: var(--font-xs);
    font-weight: 700;
    z-index: 2;
}
.badge-new {
    background: var(--info);
    color: white;
}
.badge-featured {
    background: var(--gradient-3);
    color: white;
}
.badge-sale {
    background: var(--accent);
    color: white;
}
.badge-vip {
    background: linear-gradient(135deg, #FFD740, #FFA000);
    color: #1A1A2E;
}
.product-info {
    padding: 16px;
}
.product-name {
    font-size: var(--font-base);
    font-weight: 600;
    margin-bottom: 8px;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
}
.product-price-row {
    display: flex;
    align-items: center;
    gap: 8px;
}
.product-price {
    font-size: var(--font-lg);
    font-weight: 700;
    color: var(--primary);
}
.product-old-price {
    font-size: var(--font-sm);
    color: var(--text-muted);
    text-decoration: line-through;
}
.product-discount {
    font-size: var(--font-xs);
    color: var(--accent);
    font-weight: 600;
}

/* Grid */
.grid-2 {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 12px;
}
.grid-3 {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
}

/* Badge */
.badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 20px;
    font-size: var(--font-xs);
    font-weight: 600;
}

/* Stats */
.stat-card {
    background: var(--card);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 16px;
    text-align: center;
}
.stat-value {
    font-size: var(--font-2xl);
    font-weight: 700;
    background: var(--gradient-1);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}
.stat-label {
    font-size: var(--font-xs);
    color: var(--text-secondary);
    margin-top: 4px;
}

/* Bottom Navigation */
.bottom-nav {
    position: sticky;
    bottom: 0;
    background: var(--surface);
    border-top: 1px solid var(--card-border);
    display: flex;
    justify-content: space-around;
    padding: 8px 0;
    z-index: 100;
    backdrop-filter: blur(10px);
}
.nav-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    padding: 8px 12px;
    border: none;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    transition: all var(--transition-fast);
    border-radius: var(--radius);
    font-size: var(--font-xs);
    text-decoration: none;
}
.nav-item.active {
    color: var(--primary);
}
.nav-item:hover {
    color: var(--text);
}
.nav-icon {
    font-size: 1.4rem;
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
}

/* Modal */
.modal-overlay {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0,0,0,0.7);
    z-index: 1000;
    display: flex;
    align-items: center;
    justify-content: center;
    animation: fadeIn 0.3s ease;
}
.modal-content {
    background: var(--surface);
    border: 1px solid var(--card-border);
    border-radius: var(--radius-lg);
    padding: 24px;
    width: 90%;
    max-width: 500px;
    max-height: 80vh;
    overflow-y: auto;
    animation: fadeInUp 0.3s ease;
}
.modal-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 16px;
}
.modal-title {
    font-size: var(--font-xl);
    font-weight: 700;
}
.modal-close {
    width: 36px;
    height: 36px;
    border-radius: var(--radius-full);
    background: var(--bg-light);
    border: none;
    color: var(--text);
    cursor: pointer;
    font-size: 1.2rem;
    display: flex;
    align-items: center;
    justify-content: center;
}

/* Tables */
.table-container {
    overflow-x: auto;
}
table {
    width: 100%;
    border-collapse: collapse;
}
th, td {
    padding: 12px 16px;
    text-align: left;
    border-bottom: 1px solid var(--card-border);
}
th {
    font-size: var(--font-xs);
    font-weight: 700;
    color: var(--text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.5px;
    background: var(--bg-light);
}
tr:hover td {
    background: var(--surface-hover);
}

/* Rating Stars */
.stars {
    display: inline-flex;
    gap: 2px;
}
.star {
    color: var(--text-muted);
    font-size: 1.1rem;
}
.star.filled {
    color: var(--warning);
}
.star.half {
    color: var(--warning);
    position: relative;
}

/* Wheel */
.wheel-container {
    position: relative;
    width: 280px;
    height: 280px;
    margin: 20px auto;
}
.wheel-canvas {
    width: 100%;
    height: 100%;
    border-radius: 50%;
    transition: transform 4s cubic-bezier(0.17, 0.67, 0.12, 0.99);
}
.wheel-pointer {
    position: absolute;
    top: -10px;
    left: 50%;
    transform: translateX(-50%);
    width: 0;
    height: 0;
    border-left: 15px solid transparent;
    border-right: 15px solid transparent;
    border-top: 25px solid var(--accent);
    filter: drop-shadow(0 2px 4px rgba(0,0,0,0.3));
    z-index: 10;
}
.wheel-center {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 50px;
    height: 50px;
    background: var(--gradient-1);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: var(--font-xs);
    color: white;
    box-shadow: var(--shadow);
}

/* Timer */
.timer {
    font-size: var(--font-2xl);
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--primary);
    text-align: center;
}

/* Empty State */
.empty-state {
    text-align: center;
    padding: 40px 20px;
}
.empty-icon {
    width: 80px;
    height: 80px;
    background: var(--surface);
    border-radius: var(--radius-full);
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 auto 16px;
    font-size: 2rem;
    color: var(--text-muted);
}
.empty-text {
    color: var(--text-secondary);
    font-size: var(--font-base);
}

/* Toast */
.toast-container {
    position: fixed;
    top: 20px;
    right: 20px;
    z-index: 9999;
    display: flex;
    flex-direction: column;
    gap: 8px;
}
.toast {
    background: var(--surface);
    border: 1px solid var(--card-border);
    border-radius: var(--radius);
    padding: 12px 20px;
    color: var(--text);
    font-size: var(--font-sm);
    box-shadow: var(--shadow-lg);
    animation: slideInRight 0.3s ease;
    max-width: 350px;
}
.toast.success { border-left: 4px solid var(--success); }
.toast.error { border-left: 4px solid var(--error); }
.toast.warning { border-left: 4px solid var(--warning); }
.toast.info { border-left: 4px solid var(--info); }

@keyframes slideInRight {
    from { transform: translateX(100%); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
}

/* Language Selector */
.lang-selector {
    display: flex;
    gap: 12px;
    justify-content: center;
    padding: 20px;
}
.lang-btn {
    width: 120px;
    height: 120px;
    border-radius: var(--radius-lg);
    border: 2px solid var(--card-border);
    background: var(--card);
    color: var(--text);
    cursor: pointer;
    transition: all var(--transition);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    font-size: var(--font-lg);
    font-weight: 600;
}
.lang-btn:hover {
    border-color: var(--primary);
    box-shadow: var(--shadow-glow);
    transform: scale(1.05);
}
.lang-btn .lang-flag {
    font-size: 2.5rem;
}

/* Responsive */
@media (max-width: 400px) {
    .grid-2 { grid-template-columns: 1fr; }
    .grid-3 { grid-template-columns: repeat(2, 1fr); }
    .product-image { height: 140px; }
}
"""

# ============================================================
# HTML BASE TEMPLATE
# ============================================================
BASE_HTML = """
<!DOCTYPE html>
<html lang="en" dir="ltr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="theme-color" content="#6C5CE7">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <title>{store_name}</title>
    <style>{global_css}</style>
</head>
<body>
    <div id="app">
        <!-- Splash Screen -->
        <div class="splash-screen" id="splashScreen">
            <div class="splash-logo">LX</div>
            <div class="splash-title">{store_name}</div>
            <div class="splash-loader">
                <div class="splash-loader-bar"></div>
            </div>
        </div>

        <!-- Toast Container -->
        <div class="toast-container" id="toastContainer"></div>

        <!-- Main Content -->
        <div id="mainContent" style="display:none;">
            {pages}
        </div>

        <!-- Bottom Navigation -->
        <nav class="bottom-nav" id="bottomNav" style="display:none;">
            {nav_items}
        </nav>
    </div>

    <script>
        {global_js}
    </script>
    <script>
        {page_js}
    </script>
</body>
</html>
"""

# ============================================================
# COMMON JAVASCRIPT FUNCTIONS
# ============================================================
COMMON_JS = """
// Global State
const AppState = {
    user: null,
    language: 'ar',
    cart: [],
    currentPage: 'home',
    isLoggedIn: false,
    storeInfo: {},
    featureToggles: {},
    themeColors: {},
    navigationMenu: []
};

// Translations
const Translations = {
    ar: {
        home: 'الرئيسية',
        store: 'المتجر',
        categories: 'الأقسام',
        rewards: 'المكافآت',
        orders: 'الطلبات',
        account: 'الحساب',
        login: 'تسجيل الدخول',
        register: 'إنشاء حساب',
        logout: 'تسجيل الخروج',
        username: 'اسم المستخدم',
        password: 'كلمة المرور',
        confirmPassword: 'تأكيد كلمة المرور',
        fullName: 'الاسم الكامل',
        save: 'حفظ',
        cancel: 'إلغاء',
        delete: 'حذف',
        edit: 'تعديل',
        search: 'بحث',
        noResults: 'لا توجد نتائج',
        loading: 'جاري التحميل...',
        addToCart: 'أضف إلى السلة',
        buyNow: 'اشتري الآن',
        checkout: 'إتمام الشراء',
        total: 'المجموع',
        points: 'نقطة',
        level: 'المستوى',
        price: 'السعر',
        stock: 'المخزون',
        outOfStock: 'نفذ المخزون',
        inStock: 'متوفر',
        description: 'الوصف',
        reviews: 'التقييمات',
        submitReview: 'إرسال تقييم',
        writeReview: 'اكتب تقييماً',
        yourRating: 'تقييمك',
        couponCode: 'كود الخصم',
        apply: 'تطبيق',
        clear: 'مسح',
        orderNumber: 'رقم الطلب',
        orderDate: 'تاريخ الطلب',
        status: 'الحالة',
        new: 'جديد',
        processing: 'قيد المعالجة',
        completed: 'مكتمل',
        cancelled: 'ملغي',
        dailyReward: 'المكافأة اليومية',
        claim: 'استلام',
        claimed: 'تم الاستلام',
        wheelSpin: 'عجلة الحظ',
        spin: 'دور',
        spinsLeft: 'محاولات متبقية',
        referral: 'الدعوات',
        yourReferralCode: 'رمز الدعوة الخاص بك',
        invitedUsers: 'المستخدمين المدعوين',
        support: 'الدعم الفني',
        sendMessage: 'إرسال رسالة',
        subject: 'الموضوع',
        message: 'الرسالة',
        contactSupport: 'تواصل مع الدعم',
        settings: 'الإعدادات',
        language: 'اللغة',
        changeLanguage: 'تغيير اللغة',
        profile: 'الملف الشخصي',
        orderHistory: 'سجل الطلبات',
        myPoints: 'نقاطي',
        myLevel: 'مستواي',
        referralLink: 'رابط الدعوة',
        copy: 'نسخ',
        copied: 'تم النسخ',
        confirm: 'تأكيد',
        areYouSure: 'هل أنت متأكد؟',
        yes: 'نعم',
        no: 'لا',
        back: 'رجوع',
        next: 'التالي',
        finish: 'إنهاء',
        welcome: 'مرحباً',
        guest: 'زائر',
        signInMessage: 'سجل دخولك للمتابعة',
        dontHaveAccount: 'ليس لديك حساب؟',
        alreadyHaveAccount: 'لديك حساب بالفعل؟',
        createAccount: 'إنشاء حساب جديد',
        requiredField: 'هذا الحقل مطلوب',
        passwordMismatch: 'كلمات المرور غير متطابقة',
        invalidCredentials: 'اسم المستخدم أو كلمة المرور غير صحيحة',
        registrationClosed: 'التسجيل مغلق حالياً',
        success: 'تم بنجاح',
        error: 'حدث خطأ',
        tryAgain: 'حاول مرة أخرى',
        networkError: 'خطأ في الاتصال',
        sessionExpired: 'انتهت الجلسة، الرجاء تسجيل الدخول مرة أخرى',
        forceSubscribeTitle: 'اشتراك مطلوب',
        forceSubscribeMessage: 'يرجى الاشتراك في القنوات التالية للمتابعة',
        subscribe: 'اشتراك',
        checkSubscription: 'تحقق من الاشتراك',
        subscribeFirst: 'يجب الاشتراك أولاً',
        paymentMethods: 'طرق الدفع',
        selectPayment: 'اختر طريقة الدفع',
        uploadProof: 'رفع إثبات الدفع',
        orderSummary: 'ملخص الطلب',
        discount: 'الخصم',
        pointsUsed: 'النقاط المستخدمة',
        finalTotal: 'المجموع النهائي',
        free: 'مجاني',
        vipOnly: 'VIP فقط',
        limitedOffer: 'عرض محدود',
        endsIn: 'ينتهي خلال',
        days: 'أيام',
        hours: 'ساعات',
        minutes: 'دقائق',
        seconds: 'ثواني',
        viewAll: 'عرض الكل',
        featured: 'مميز',
        newest: 'الأحدث',
        bestSelling: 'الأكثر مبيعاً',
        specialOffers: 'عروض خاصة',
        suggestedForYou: 'مقترحة لك',
        noOrders: 'لا توجد طلبات',
        emptyCart: 'السلة فارغة',
        startShopping: 'ابدأ التسوق',
        pointsHistory: 'سجل النقاط',
        earnedPoints: 'نقاط مكتسبة',
        spentPoints: 'نقاط مستخدمة',
        reason: 'السبب',
        date: 'التاريخ',
        time: 'الوقت',
    },
    en: {
        home: 'Home',
        store: 'Store',
        categories: 'Categories',
        rewards: 'Rewards',
        orders: 'Orders',
        account: 'Account',
        login: 'Login',
        register: 'Register',
        logout: 'Logout',
        username: 'Username',
        password: 'Password',
        confirmPassword: 'Confirm Password',
        fullName: 'Full Name',
        save: 'Save',
        cancel: 'Cancel',
        delete: 'Delete',
        edit: 'Edit',
        search: 'Search',
        noResults: 'No results found',
        loading: 'Loading...',
        addToCart: 'Add to Cart',
        buyNow: 'Buy Now',
        checkout: 'Checkout',
        total: 'Total',
        points: 'Points',
        level: 'Level',
        price: 'Price',
        stock: 'Stock',
        outOfStock: 'Out of Stock',
        inStock: 'In Stock',
        description: 'Description',
        reviews: 'Reviews',
        submitReview: 'Submit Review',
        writeReview: 'Write a Review',
        yourRating: 'Your Rating',
        couponCode: 'Coupon Code',
        apply: 'Apply',
        clear: 'Clear',
        orderNumber: 'Order Number',
        orderDate: 'Order Date',
        status: 'Status',
        new: 'New',
        processing: 'Processing',
        completed: 'Completed',
        cancelled: 'Cancelled',
        dailyReward: 'Daily Reward',
        claim: 'Claim',
        claimed: 'Claimed',
        wheelSpin: 'Wheel of Fortune',
        spin: 'Spin',
        spinsLeft: 'Spins Left',
        referral: 'Referrals',
        yourReferralCode: 'Your Referral Code',
        invitedUsers: 'Invited Users',
        support: 'Support',
        sendMessage: 'Send Message',
        subject: 'Subject',
        message: 'Message',
        contactSupport: 'Contact Support',
        settings: 'Settings',
        language: 'Language',
        changeLanguage: 'Change Language',
        profile: 'Profile',
        orderHistory: 'Order History',
        myPoints: 'My Points',
        myLevel: 'My Level',
        referralLink: 'Referral Link',
        copy: 'Copy',
        copied: 'Copied',
        confirm: 'Confirm',
        areYouSure: 'Are you sure?',
        yes: 'Yes',
        no: 'No',
        back: 'Back',
        next: 'Next',
        finish: 'Finish',
        welcome: 'Welcome',
        guest: 'Guest',
        signInMessage: 'Sign in to continue',
        dontHaveAccount: "Don't have an account?",
        alreadyHaveAccount: 'Already have an account?',
        createAccount: 'Create New Account',
        requiredField: 'This field is required',
        passwordMismatch: 'Passwords do not match',
        invalidCredentials: 'Invalid username or password',
        registrationClosed: 'Registration is currently closed',
        success: 'Success',
        error: 'Error occurred',
        tryAgain: 'Try Again',
        networkError: 'Network error',
        sessionExpired: 'Session expired, please login again',
        forceSubscribeTitle: 'Subscription Required',
        forceSubscribeMessage: 'Please subscribe to the following channels to continue',
        subscribe: 'Subscribe',
        checkSubscription: 'Check Subscription',
        subscribeFirst: 'You must subscribe first',
        paymentMethods: 'Payment Methods',
        selectPayment: 'Select Payment Method',
        uploadProof: 'Upload Payment Proof',
        orderSummary: 'Order Summary',
        discount: 'Discount',
        pointsUsed: 'Points Used',
        finalTotal: 'Final Total',
        free: 'Free',
        vipOnly: 'VIP Only',
        limitedOffer: 'Limited Offer',
        endsIn: 'Ends in',
        days: 'Days',
        hours: 'Hours',
        minutes: 'Minutes',
        seconds: 'Seconds',
        viewAll: 'View All',
        featured: 'Featured',
        newest: 'Newest',
        bestSelling: 'Best Selling',
        specialOffers: 'Special Offers',
        suggestedForYou: 'Suggested For You',
        noOrders: 'No orders found',
        emptyCart: 'Cart is empty',
        startShopping: 'Start Shopping',
        pointsHistory: 'Points History',
        earnedPoints: 'Points Earned',
        spentPoints: 'Points Spent',
        reason: 'Reason',
        date: 'Date',
        time: 'Time',
    }
};

// Helper function to get translation
function t(key) {
    return (Translations[AppState.language] && Translations[AppState.language][key]) || key;
}

// API calls
async function apiCall(endpoint, method = 'GET', data = null) {
    try {
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'X-Telegram-ID': AppState.user ? AppState.user.telegram_id : '',
                'X-User-ID': AppState.user ? AppState.user.id : '',
                'X-Language': AppState.language
            }
        };
        if (data) {
            options.body = JSON.stringify(data);
        }
        const response = await fetch(endpoint, options);
        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        return { success: false, message: t('networkError') };
    }
}

// Toast notifications
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.animation = 'slideInRight 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// Page navigation
function navigateTo(page) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    const targetPage = document.getElementById('page-' + page);
    if (targetPage) {
        targetPage.classList.add('active');
        AppState.currentPage = page;
        // Update nav
        document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
        const navItem = document.querySelector(`.nav-item[data-page="${page}"]`);
        if (navItem) navItem.classList.add('active');
    }
}

// Format currency
function formatCurrency(amount) {
    const currency = AppState.storeInfo.currency || 'USD';
    return new Intl.NumberFormat(AppState.language === 'ar' ? 'ar-SA' : 'en-US', {
        style: 'currency',
        currency: currency,
        minimumFractionDigits: 2
    }).format(amount);
}

// Format number
function formatNumber(num) {
    return new Intl.NumberFormat(AppState.language === 'ar' ? 'ar-SA' : 'en-US').format(num);
}

// Generate star rating HTML
function generateStars(rating) {
    let html = '<div class="stars">';
    for (let i = 1; i <= 5; i++) {
        if (i <= Math.floor(rating)) {
            html += '<span class="star filled">&#9733;</span>';
        } else if (i - 0.5 <= rating) {
            html += '<span class="star half">&#9733;</span>';
        } else {
            html += '<span class="star">&#9734;</span>';
        }
    }
    html += '</div>';
    return html;
}

// Initialize app
async function initApp() {
    // Show splash for 2 seconds
    setTimeout(async () => {
        document.getElementById('splashScreen').classList.add('hidden');
        document.getElementById('mainContent').style.display = 'block';
        document.getElementById('bottomNav').style.display = 'flex';
        
        // Load store info
        await loadStoreInfo();
        
        // Check if user is logged in via session/localStorage
        const savedUser = localStorage.getItem('luxemart_user');
        const savedLang = localStorage.getItem('luxemart_lang');
        
        if (savedLang) {
            AppState.language = savedLang;
        }
        
        if (savedUser) {
            try {
                AppState.user = JSON.parse(savedUser);
                AppState.isLoggedIn = true;
            } catch(e) {
                localStorage.removeItem('luxemart_user');
            }
        }
        
        // Check if language needs to be selected
        if (!savedLang) {
            navigateTo('language');
        } else if (!AppState.isLoggedIn) {
            navigateTo('login');
        } else {
            navigateTo('home');
            loadHomePage();
        }
    }, 2000);
}

// Load store info
async function loadStoreInfo() {
    const result = await apiCall('/api/store/info');
    if (result.success) {
        AppState.storeInfo = result.data;
        AppState.featureToggles = result.data.features || {};
        AppState.themeColors = result.data.theme || {};
        AppState.navigationMenu = result.data.navigation || [];
    }
}

// Load home page content
async function loadHomePage() {
    const result = await apiCall('/api/store/home');
    if (result.success) {
        renderHomePage(result.data);
    }
}

// Render home page
function renderHomePage(data) {
    const homePage = document.getElementById('page-home');
    if (!homePage) return;
    
    let html = `
        <div class="header">
            <div class="header-title">${AppState.storeInfo.name || 'LUXEMART'}</div>
            <button class="header-back" onclick="navigateTo('account')">&#9776;</button>
        </div>
        <div class="container" style="padding-top:16px;padding-bottom:80px;">
    `;
    
    // Banner
    if (data.banner_url) {
        html += `
            <div class="card" style="padding:0;margin-bottom:16px;overflow:hidden;border-radius:var(--radius-lg);">
                <img src="${data.banner_url}" alt="Banner" style="width:100%;height:180px;object-fit:cover;">
            </div>
        `;
    }
    
    // Search bar
    html += `
        <div class="form-group">
            <input type="text" class="form-input" placeholder="${t('search')}..." onkeyup="searchProducts(this.value)">
        </div>
    `;
    
    // Featured products
    if (data.featured_products && data.featured_products.length > 0) {
        html += `<h3 style="margin:16px 0 12px;font-size:var(--font-lg);">${t('featured')}</h3>`;
        html += '<div class="grid-2">';
        data.featured_products.forEach(product => {
            html += renderProductCard(product);
        });
        html += '</div>';
    }
    
    // New products
    if (data.new_products && data.new_products.length > 0) {
        html += `<h3 style="margin:16px 0 12px;font-size:var(--font-lg);">${t('newest')}</h3>`;
        html += '<div class="grid-2">';
        data.new_products.forEach(product => {
            html += renderProductCard(product);
        });
        html += '</div>';
    }
    
    // Categories
    if (data.categories && data.categories.length > 0) {
        html += `<h3 style="margin:16px 0 12px;font-size:var(--font-lg);">${t('categories')}</h3>`;
        html += '<div class="grid-3">';
        data.categories.forEach(cat => {
            html += `
                <div class="card" style="text-align:center;cursor:pointer;padding:16px;" onclick="navigateTo('store');filterByCategory(${cat.id});">
                    <div style="width:50px;height:50px;background:var(--gradient-1);border-radius:var(--radius);margin:0 auto 8px;display:flex;align-items:center;justify-content:center;font-weight:700;color:white;font-size:1.2rem;">
                        ${(cat.name || 'CAT').charAt(0).toUpperCase()}
                    </div>
                    <div style="font-size:var(--font-sm);font-weight:600;">${AppState.language === 'ar' ? (cat.name_ar || cat.name) : cat.name}</div>
                    <div style="font-size:var(--font-xs);color:var(--text-muted);">${cat.product_count || 0} ${t('products')}</div>
                </div>
            `;
        });
        html += '</div>';
    }
    
    html += '</div>';
    homePage.innerHTML = html;
}

// Render single product card
function renderProductCard(product) {
    const price = parseFloat(product.price) || 0;
    const oldPrice = parseFloat(product.old_price) || null;
    const discount = oldPrice ? Math.round((1 - price / oldPrice) * 100) : 0;
    
    let badgeHtml = '';
    if (product.is_featured) badgeHtml += '<span class="product-badge badge-featured">' + t('featured') + '</span>';
    if (product.is_new) badgeHtml += '<span class="product-badge badge-new">' + t('newest') + '</span>';
    if (product.is_vip) badgeHtml += '<span class="product-badge badge-vip">VIP</span>';
    if (discount > 0) badgeHtml += '<span class="product-badge badge-sale">-' + discount + '%</span>';
    
    return `
        <div class="product-card" onclick="viewProduct(${product.id})">
            <div class="product-image">
                ${product.image_url ? `<img src="${product.image_url}" alt="${product.name}" loading="lazy">` : 
                `<div class="product-image-placeholder">${(product.name || 'P').charAt(0)}</div>`}
                ${badgeHtml}
            </div>
            <div class="product-info">
                <div class="product-name">${product.name}</div>
                <div class="product-price-row">
                    <span class="product-price">${formatCurrency(price)}</span>
                    ${oldPrice ? `<span class="product-old-price">${formatCurrency(oldPrice)}</span>` : ''}
                </div>
            </div>
        </div>
    `;
}

// View product details
async function viewProduct(productId) {
    const result = await apiCall(`/api/products/${productId}`);
    if (result.success) {
        showProductModal(result.data);
    }
}

// Show product modal
function showProductModal(product) {
    const modal = document.createElement('div');
    modal.className = 'modal-overlay';
    modal.onclick = function(e) { if (e.target === modal) modal.remove(); };
    
    const reviewsHtml = product.reviews ? product.reviews.map(r => `
        <div style="padding:12px 0;border-bottom:1px solid var(--card-border);">
            ${generateStars(r.rating)}
            <p style="font-size:var(--font-sm);margin-top:4px;">${r.comment || ''}</p>
            <span style="font-size:var(--font-xs);color:var(--text-muted);">${r.username || 'User'} - ${r.created_at || ''}</span>
        </div>
    `).join('') : '';
    
    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <div class="modal-title">${product.name}</div>
                <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">&#10005;</button>
            </div>
            <div class="product-image" style="height:200px;border-radius:var(--radius);margin-bottom:16px;">
                ${product.image_url ? `<img src="${product.image_url}" alt="${product.name}">` : 
                `<div class="product-image-placeholder" style="width:80px;height:80px;font-size:2rem;">${(product.name||'P').charAt(0)}</div>`}
            </div>
            <p style="color:var(--text-secondary);margin-bottom:16px;">${product.description || t('noDescription')}</p>
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px;">
                <span style="font-size:var(--font-2xl);font-weight:700;color:var(--primary);">${formatCurrency(product.price)}</span>
                ${product.old_price ? `<span style="text-decoration:line-through;color:var(--text-muted);">${formatCurrency(product.old_price)}</span>` : ''}
            </div>
            ${product.stock > 0 ? `<p style="color:var(--success);font-size:var(--font-sm);">${t('inStock')}: ${product.stock}</p>` : 
            `<p style="color:var(--error);font-size:var(--font-sm);">${t('outOfStock')}</p>`}
            ${product.average_rating ? `<div style="margin:8px 0;">${generateStars(product.average_rating)} <span style="font-size:var(--font-sm);color:var(--text-muted);">(${product.total_reviews || 0})</span></div>` : ''}
            <div style="display:flex;gap:8px;margin-top:16px;">
                <button class="btn btn-primary btn-block" onclick="addToCart(${product.id})" ${product.stock <= 0 ? 'disabled' : ''}>${t('addToCart')}</button>
                <button class="btn btn-accent btn-block" onclick="buyNow(${product.id})" ${product.stock <= 0 ? 'disabled' : ''}>${t('buyNow')}</button>
            </div>
            ${reviewsHtml ? `<h4 style="margin-top:20px;">${t('reviews')}</h4>${reviewsHtml}` : ''}
        </div>
    `;
    document.body.appendChild(modal);
}

// Add to cart
async function addToCart(productId) {
    if (!AppState.isLoggedIn) {
        showToast(t('signInMessage'), 'warning');
        navigateTo('login');
        return;
    }
    const result = await apiCall('/api/cart/add', 'POST', { product_id: productId, quantity: 1 });
    if (result.success) {
        showToast(t('addedToCart'), 'success');
        updateCartCount();
    } else {
        showToast(result.message || t('error'), 'error');
    }
}

// Buy now
async function buyNow(productId) {
    await addToCart(productId);
    navigateTo('cart');
    loadCart();
}

// Update cart count badge
async function updateCartCount() {
    const result = await apiCall('/api/cart/count');
    if (result.success) {
        const badge = document.getElementById('cartCountBadge');
        if (badge) {
            badge.textContent = result.count;
            badge.style.display = result.count > 0 ? 'inline' : 'none';
        }
    }
}

// Search products
let searchTimeout;
function searchProducts(query) {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(async () => {
        if (query.length < 2) return;
        const result = await apiCall(`/api/products/search?q=${encodeURIComponent(query)}`);
        if (result.success && result.data.length > 0) {
            const searchResults = document.getElementById('searchResults');
            if (searchResults) {
                searchResults.innerHTML = result.data.map(p => renderProductCard(p)).join('');
                searchResults.style.display = 'block';
            }
        }
    }, 300);
}

// Initialize on load
document.addEventListener('DOMContentLoaded', initApp);
"""

# ============================================================
# HTML PAGES
# ============================================================

# Language Selection Page
LANGUAGE_PAGE_HTML = """
<div class="page active" id="page-language">
    <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:80vh;padding:20px;">
        <div style="font-size:4rem;margin-bottom:20px;background:var(--gradient-1);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;font-weight:700;">LX</div>
        <h2 style="margin-bottom:30px;text-align:center;font-size:var(--font-xl);">Select Language / اختر اللغة</h2>
        <div class="lang-selector">
            <button class="lang-btn" onclick="selectLanguage('ar')">
                <span class="lang-flag">&#1593;</span>
                <span>العربية</span>
            </button>
            <button class="lang-btn" onclick="selectLanguage('en')">
                <span class="lang-flag">EN</span>
                <span>English</span>
            </button>
        </div>
    </div>
</div>
"""

# Login Page
LOGIN_PAGE_HTML = """
<div class="page" id="page-login">
    <div class="header">
        <div class="header-title" id="loginTitle">LUXEMART</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:40px;">
        <div style="text-align:center;margin-bottom:30px;">
            <div style="width:60px;height:60px;background:var(--gradient-1);border-radius:var(--radius);margin:0 auto 16px;display:flex;align-items:center;justify-content:center;font-weight:700;color:white;font-size:1.5rem;">LX</div>
            <h2 id="signInTitle">Sign In</h2>
            <p style="color:var(--text-secondary);" id="signInMessage">Sign in to continue</p>
        </div>
        <form id="loginForm" onsubmit="handleLogin(event)">
            <div class="form-group">
                <label class="form-label" for="loginUsername" id="usernameLabel">Username</label>
                <input type="text" class="form-input" id="loginUsername" required>
            </div>
            <div class="form-group">
                <label class="form-label" for="loginPassword" id="passwordLabel">Password</label>
                <input type="password" class="form-input" id="loginPassword" required>
            </div>
            <div id="loginError" style="color:var(--error);font-size:var(--font-sm);margin-bottom:12px;display:none;"></div>
            <button type="submit" class="btn btn-primary btn-block btn-lg" id="loginBtn">Login</button>
        </form>
        <div style="text-align:center;margin-top:20px;">
            <p style="color:var(--text-secondary);font-size:var(--font-sm);" id="noAccountText">Dont have an account</p>
            <button class="btn btn-outline btn-block" onclick="navigateTo('register')" style="margin-top:8px;" id="createAccountBtn">Create New Account</button>
        </div>
        <div style="text-align:center;margin-top:12px;">
            <button class="btn btn-secondary btn-block" onclick="navigateTo('language')" id="changeLangBtn">Change Language</button>
        </div>
    </div>
</div>
"""

# Register Page
REGISTER_PAGE_HTML = """
<div class="page" id="page-register">
    <div class="header">
        <button class="header-back" onclick="navigateTo('login')">&#8592;</button>
        <div class="header-title" id="registerTitle">Create Account</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:20px;">
        <form id="registerForm" onsubmit="handleRegister(event)">
            <div class="form-group">
                <label class="form-label" for="regFullName" id="fullNameLabel">Full Name</label>
                <input type="text" class="form-input" id="regFullName">
            </div>
            <div class="form-group">
                <label class="form-label" for="regUsername" id="regUsernameLabel">Username</label>
                <input type="text" class="form-input" id="regUsername" required minlength="3">
            </div>
            <div class="form-group">
                <label class="form-label" for="regPassword" id="regPasswordLabel">Password</label>
                <input type="password" class="form-input" id="regPassword" required minlength="6">
            </div>
            <div class="form-group">
                <label class="form-label" for="regConfirmPassword" id="confirmPasswordLabel">Confirm Password</label>
                <input type="password" class="form-input" id="regConfirmPassword" required minlength="6">
            </div>
            <div class="form-group">
                <label class="form-label" for="regReferral" id="referralLabel">Referral Code (Optional)</label>
                <input type="text" class="form-input" id="regReferral">
            </div>
            <div id="registerError" style="color:var(--error);font-size:var(--font-sm);margin-bottom:12px;display:none;"></div>
            <button type="submit" class="btn btn-primary btn-block btn-lg" id="registerBtn">Create Account</button>
        </form>
        <div style="text-align:center;margin-top:20px;">
            <p style="color:var(--text-secondary);font-size:var(--font-sm);" id="haveAccountText">Already have an account?</p>
            <button class="btn btn-outline btn-block" onclick="navigateTo('login')" style="margin-top:8px;" id="signInBtn">Sign In</button>
        </div>
    </div>
</div>
"""

# Home Page
HOME_PAGE_HTML = """
<div class="page" id="page-home">
    <div class="header">
        <div class="header-title" id="storeName">LUXEMART PRO</div>
        <button class="header-back" onclick="toggleSideMenu()">&#9776;</button>
    </div>
    <div class="container" style="padding-top:8px;padding-bottom:80px;" id="homeContent">
        <div style="text-align:center;padding:40px;color:var(--text-secondary);">
            <div class="loading-spinner" style="width:40px;height:40px;border:3px solid var(--surface);border-top-color:var(--primary);border-radius:50%;animation:spin 0.8s linear infinite;margin:0 auto 16px;"></div>
            <p>Loading...</p>
        </div>
    </div>
    <style>
        @keyframes spin { to { transform: rotate(360deg); } }
    </style>
</div>
"""

# Store Page
STORE_PAGE_HTML = """
<div class="page" id="page-store">
    <div class="header">
        <button class="header-back" onclick="navigateTo('home')">&#8592;</button>
        <div class="header-title">Store</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:8px;padding-bottom:80px;">
        <div class="form-group">
            <input type="text" class="form-input" placeholder="Search products..." oninput="searchStoreProducts(this.value)" id="storeSearch">
        </div>
        <div style="display:flex;gap:8px;margin-bottom:16px;overflow-x:auto;padding-bottom:8px;" id="categoryFilters">
            <button class="btn btn-sm btn-primary" onclick="filterByCategory(null)" id="catAll">All</button>
        </div>
        <div class="grid-2" id="storeProducts">
            <div style="text-align:center;padding:40px;grid-column:1/-1;color:var(--text-secondary);">Loading...</div>
        </div>
    </div>
</div>
"""

# Categories Page
CATEGORIES_PAGE_HTML = """
<div class="page" id="page-categories">
    <div class="header">
        <div class="header-title">Categories</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="categoriesList">
        <div style="text-align:center;padding:40px;color:var(--text-secondary);">Loading...</div>
    </div>
</div>
"""

# Product Detail Page (Modal-based, rendered via JS)

# Cart Page
CART_PAGE_HTML = """
<div class="page" id="page-cart">
    <div class="header">
        <button class="header-back" onclick="navigateTo('store')">&#8592;</button>
        <div class="header-title">Cart</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="cartContent">
        <div style="text-align:center;padding:40px;color:var(--text-secondary);">Loading...</div>
    </div>
</div>
"""

# Orders Page
ORDERS_PAGE_HTML = """
<div class="page" id="page-orders">
    <div class="header">
        <div class="header-title">My Orders</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="ordersList">
        <div style="text-align:center;padding:40px;color:var(--text-secondary);">Loading...</div>
    </div>
</div>
"""

# Rewards Page
REWARDS_PAGE_HTML = """
<div class="page" id="page-rewards">
    <div class="header">
        <div class="header-title">Rewards</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="rewardsContent">
        <!-- Points Balance -->
        <div class="card card-glass" style="text-align:center;margin-bottom:16px;">
            <div style="font-size:var(--font-sm);color:var(--text-secondary);">Your Balance</div>
            <div style="font-size:var(--font-4xl);font-weight:700;background:var(--gradient-1);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;" id="pointsBalance">0</div>
            <div style="font-size:var(--font-sm);color:var(--text-muted);">Points</div>
        </div>
        
        <!-- Daily Reward -->
        <div class="card" style="margin-bottom:16px;" id="dailyRewardCard">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                    <h4>Daily Reward</h4>
                    <p style="color:var(--text-secondary);font-size:var(--font-sm);" id="dailyRewardInfo">+10 Points</p>
                </div>
                <button class="btn btn-primary" onclick="claimDailyReward()" id="dailyRewardBtn">Claim</button>
            </div>
            <div id="dailyRewardTimer" style="margin-top:8px;display:none;"></div>
        </div>
        
        <!-- Wheel of Fortune -->
        <div class="card" style="margin-bottom:16px;text-align:center;" id="wheelCard">
            <h4 style="margin-bottom:12px;">Wheel of Fortune</h4>
            <div class="wheel-container">
                <div class="wheel-pointer"></div>
                <canvas class="wheel-canvas" id="wheelCanvas" width="280" height="280"></canvas>
                <div class="wheel-center">SPIN</div>
            </div>
            <button class="btn btn-accent" onclick="spinWheel()" id="spinBtn">Spin Now</button>
            <p style="font-size:var(--font-xs);color:var(--text-muted);margin-top:8px;" id="spinsRemaining">3 spins remaining</p>
        </div>
        
        <!-- Referral -->
        <div class="card" style="margin-bottom:16px;">
            <h4>Referral Program</h4>
            <p style="color:var(--text-secondary);font-size:var(--font-sm);margin:8px 0;">Invite friends and earn points!</p>
            <div style="display:flex;gap:8px;align-items:center;">
                <input type="text" class="form-input" id="referralLink" readonly style="flex:1;">
                <button class="btn btn-primary btn-sm" onclick="copyReferralLink()">Copy</button>
            </div>
            <div style="margin-top:8px;">
                <span class="badge" style="background:var(--primary);">Invited: <span id="referralCount">0</span></span>
                <span class="badge" style="background:var(--success);">+<span id="referralReward">25</span> Points per invite</span>
            </div>
        </div>
        
        <!-- Points History -->
        <div class="card">
            <h4>Points History</h4>
            <div id="pointsHistoryList" style="max-height:300px;overflow-y:auto;margin-top:8px;">
                <p style="color:var(--text-muted);text-align:center;">Loading...</p>
            </div>
        </div>
    </div>
</div>
"""

# Account Page
ACCOUNT_PAGE_HTML = """
<div class="page" id="page-account">
    <div class="header">
        <div class="header-title">My Account</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="accountContent">
        <div class="card card-glass" style="text-align:center;margin-bottom:16px;">
            <div style="width:70px;height:70px;background:var(--gradient-1);border-radius:var(--radius-full);margin:0 auto 12px;display:flex;align-items:center;justify-content:center;font-size:1.8rem;font-weight:700;color:white;" id="avatarInitial">U</div>
            <h3 id="accountName">User</h3>
            <p style="color:var(--text-secondary);" id="accountUsername">@username</p>
            <div style="display:flex;gap:8px;justify-content:center;margin-top:8px;">
                <span class="badge" style="background:var(--primary);">Level <span id="accountLevel">1</span></span>
                <span class="badge" style="background:var(--success);"><span id="accountPoints">0</span> Points</span>
            </div>
        </div>
        
        <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="navigateTo('orders');loadOrders();">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>My Orders</span>
                <span style="color:var(--text-muted);">&#8594;</span>
            </div>
        </div>
        <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="navigateTo('rewards');loadRewards();">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>Rewards & Points</span>
                <span style="color:var(--text-muted);">&#8594;</span>
            </div>
        </div>
        <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="openSupportModal();">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>Contact Support</span>
                <span style="color:var(--text-muted);">&#8594;</span>
            </div>
        </div>
        <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="navigateTo('language')">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>Change Language</span>
                <span style="color:var(--text-muted);" id="currentLangDisplay">AR</span>
            </div>
        </div>
        <button class="btn btn-secondary btn-block" onclick="handleLogout()" style="margin-top:16px;color:var(--error);">Logout</button>
    </div>
</div>
"""

# Admin Dashboard Page
ADMIN_PAGE_HTML = """
<div class="page" id="page-admin">
    <div class="header">
        <button class="header-back" onclick="navigateTo('account')">&#8592;</button>
        <div class="header-title">Admin Panel</div>
        <span></span>
    </div>
    <div class="container" style="padding-top:16px;padding-bottom:80px;" id="adminContent">
        <div id="adminLoginForm" style="display:block;">
            <h3 style="text-align:center;margin-bottom:20px;">Admin Access</h3>
            <form onsubmit="adminLogin(event)">
                <div class="form-group">
                    <label class="form-label">Username</label>
                    <input type="text" class="form-input" id="adminUsername" required>
                </div>
                <div class="form-group">
                    <label class="form-label">Password</label>
                    <input type="password" class="form-input" id="adminPassword" required>
                </div>
                <div id="adminLoginError" style="color:var(--error);margin-bottom:12px;display:none;"></div>
                <button type="submit" class="btn btn-primary btn-block">Login to Admin</button>
            </form>
        </div>
        <div id="adminDashboard" style="display:none;">
            <!-- Stats -->
            <div class="grid-2" style="margin-bottom:20px;" id="adminStats"></div>
            
            <!-- Menu -->
            <div id="adminMenu">
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('users')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Users Management</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('products')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Products Management</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('orders')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Orders Management</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('categories')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Categories Management</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('coupons')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Coupons Management</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('settings')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>System Settings</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('broadcast')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Broadcast Message</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('tickets')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>Support Tickets</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
                <div class="card" style="margin-bottom:8px;cursor:pointer;" onclick="showAdminSection('logs')">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <span>System Logs</span>
                        <span style="color:var(--text-muted);">&#8594;</span>
                    </div>
                </div>
            </div>
            
            <!-- Section Content -->
            <div id="adminSectionContent" style="margin-top:16px;"></div>
            
            <button class="btn btn-secondary btn-block" onclick="adminLogout()" style="margin-top:16px;">Logout Admin</button>
        </div>
    </div>
</div>
"""

# ============================================================
# FLASK ROUTES
# ============================================================
@flask_app.route('/')
def index():
    """Main Web App entry point"""
    tg_id = request.args.get('tg_id', '')
    
    # Build all pages HTML
    pages_html = LANGUAGE_PAGE_HTML + LOGIN_PAGE_HTML + REGISTER_PAGE_HTML + HOME_PAGE_HTML + \
                 STORE_PAGE_HTML + CATEGORIES_PAGE_HTML + CART_PAGE_HTML + ORDERS_PAGE_HTML + \
                 REWARDS_PAGE_HTML + ACCOUNT_PAGE_HTML + ADMIN_PAGE_HTML
    
    # Build navigation items
    nav_items = """
        <button class="nav-item active" data-page="home" onclick="navigateTo('home');loadHomePage();">
            <span class="nav-icon">&#9750;</span>
            <span>Home</span>
        </button>
        <button class="nav-item" data-page="store" onclick="navigateTo('store');loadStore();">
            <span class="nav-icon">&#9733;</span>
            <span>Store</span>
        </button>
        <button class="nav-item" data-page="cart" onclick="navigateTo('cart');loadCart();">
            <span class="nav-icon">&#9737;</span>
            <span>Cart</span>
            <span id="cartCountBadge" style="background:var(--accent);color:white;border-radius:50%;width:18px;height:18px;display:none;font-size:10px;line-height:18px;text-align:center;">0</span>
        </button>
        <button class="nav-item" data-page="rewards" onclick="navigateTo('rewards');loadRewards();">
            <span class="nav-icon">&#9731;</span>
            <span>Rewards</span>
        </button>
        <button class="nav-item" data-page="account" onclick="navigateTo('account');loadAccount();">
            <span class="nav-icon">&#9787;</span>
            <span>Account</span>
        </button>
    """
    
    store_name = db.get_setting('store_name', 'LUXEMART PRO')
    
    # Build final HTML
    html = BASE_HTML.format(
        store_name=store_name,
        global_css=GLOBAL_CSS,
        pages=pages_html,
        nav_items=nav_items,
        global_js=COMMON_JS,
        page_js=PAGE_JS
    )
    
    return render_template_string(html)

# ============================================================
# API ROUTES - Store Info
# ============================================================
@flask_app.route('/api/store/info')
def api_store_info():
    """Get store information"""
    try:
        store_info = SettingsManager.get_store_info()
        features = SettingsManager.get_feature_toggles()
        theme = SettingsManager.get_theme_colors()
        navigation = SettingsManager.get_navigation_menu(
            request.headers.get('X-Language', 'en')
        )
        
        return jsonify({
            'success': True,
            'data': {
                **store_info,
                'features': features,
                'theme': theme,
                'navigation': navigation
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/store/home')
def api_store_home():
    """Get home page data"""
    try:
        featured = ProductManager.get_all_products(featured_only=True, limit=10)
        new_products = ProductManager.get_all_products(new_only=True, limit=10)
        categories = CategoryManager.get_all_categories()
        banner = db.get_setting('store_banner_url', '')
        
        return jsonify({
            'success': True,
            'data': {
                'featured_products': featured,
                'new_products': new_products,
                'categories': categories,
                'banner_url': banner
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Authentication
# ============================================================
@flask_app.route('/api/auth/login', methods=['POST'])
def api_login():
    """User login"""
    try:
        data = request.get_json()
        username = data.get('username', '')
        password = data.get('password', '')
        
        success, message, user = UserManager.authenticate(username, password)
        
        if success:
            # Remove sensitive data
            safe_user = {k: v for k, v in user.items() if k != 'password_hash'}
            return jsonify({
                'success': True,
                'message': message,
                'user': safe_user
            })
        else:
            return jsonify({'success': False, 'message': message})
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/auth/register', methods=['POST'])
def api_register():
    """User registration"""
    try:
        # Check if registration is enabled
        if not SettingsManager.get_bool_setting('registration_enabled', True):
            return jsonify({'success': False, 'message': 'Registration is currently disabled'})
        
        data = request.get_json()
        telegram_id = int(request.headers.get('X-Telegram-ID', 0))
        username = data.get('username', '')
        password = data.get('password', '')
        full_name = data.get('full_name', '')
        language = data.get('language', 'ar')
        referral_code = data.get('referral_code', '')
        
        if not telegram_id:
            telegram_id = int(data.get('telegram_id', 0))
        
        if not telegram_id:
            return jsonify({'success': False, 'message': 'Telegram ID is required'})
        
        success, message, user_id = UserManager.create_user(
            telegram_id, username, password, full_name, language, referral_code
        )
        
        if success:
            user = UserManager.get_user_by_id(user_id)
            if user:
                notifier.notify_new_user(user)
            return jsonify({'success': True, 'message': message, 'user_id': user_id})
        else:
            return jsonify({'success': False, 'message': message})
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Products
# ============================================================
@flask_app.route('/api/products')
def api_products():
    """Get products list"""
    try:
        category_id = request.args.get('category_id', type=int)
        featured = request.args.get('featured', type=int)
        new = request.args.get('new', type=int)
        search = request.args.get('search', '')
        sort = request.args.get('sort', 'id_desc')
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        products = ProductManager.get_all_products(
            category_id=category_id,
            featured_only=bool(featured),
            new_only=bool(new),
            search=search,
            sort_by=sort,
            limit=limit,
            offset=offset
        )
        
        return jsonify({
            'success': True,
            'data': products,
            'count': len(products)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/products/<int:product_id>')
def api_product_detail(product_id):
    """Get product details"""
    try:
        product = ProductManager.get_product(product_id)
        if not product:
            return jsonify({'success': False, 'message': 'Product not found'})
        
        product['reviews'] = ProductManager.get_product_reviews(product_id)
        product['average_rating'] = ProductManager.get_average_rating(product_id)
        product['total_reviews'] = len(product['reviews'])
        
        return jsonify({'success': True, 'data': product})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/products/search')
def api_products_search():
    """Search products"""
    try:
        query = request.args.get('q', '')
        if len(query) < 2:
            return jsonify({'success': True, 'data': []})
        
        products = ProductManager.get_all_products(search=query, limit=20)
        return jsonify({'success': True, 'data': products})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Categories
# ============================================================
@flask_app.route('/api/categories')
def api_categories():
    """Get all categories"""
    try:
        categories = CategoryManager.get_all_categories()
        return jsonify({'success': True, 'data': categories})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Cart
# ============================================================
@flask_app.route('/api/cart')
def api_cart():
    """Get user's cart"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        cart_items = CartManager.get_cart(user_id)
        total = CartManager.get_cart_total(user_id)
        
        return jsonify({
            'success': True,
            'data': cart_items,
            'total': total,
            'count': len(cart_items)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/cart/add', methods=['POST'])
def api_cart_add():
    """Add item to cart"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        product_id = data.get('product_id')
        quantity = data.get('quantity', 1)
        
        CartManager.add_to_cart(user_id, product_id, quantity)
        count = CartManager.get_cart_count(user_id)
        
        return jsonify({'success': True, 'message': 'Added to cart', 'count': count})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/cart/remove', methods=['POST'])
def api_cart_remove():
    """Remove item from cart"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        product_id = data.get('product_id')
        
        CartManager.remove_from_cart(user_id, product_id)
        
        return jsonify({'success': True, 'message': 'Removed from cart'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/cart/count')
def api_cart_count():
    """Get cart count"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': True, 'count': 0})
        
        count = CartManager.get_cart_count(user_id)
        return jsonify({'success': True, 'count': count})
    except Exception as e:
        return jsonify({'success': False, 'count': 0})

# ============================================================
# API ROUTES - Orders
# ============================================================
@flask_app.route('/api/orders', methods=['POST'])
def api_create_order():
    """Create a new order"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        cart_items = CartManager.get_cart(user_id)
        
        if not cart_items:
            return jsonify({'success': False, 'message': 'Cart is empty'})
        
        items = [{'product_id': item['product_id'], 'quantity': item['quantity']} for item in cart_items]
        coupon_code = data.get('coupon_code', '')
        points_to_use = data.get('points_to_use', 0)
        payment_method = data.get('payment_method', 'manual')
        
        success, message, order_data = OrderManager.create_order(
            user_id, items, coupon_code, points_to_use, payment_method
        )
        
        if success:
            CartManager.clear_cart(user_id)
            notifier.notify_new_order(order_data)
            
        return jsonify({'success': success, 'message': message, 'order': order_data})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/orders/user')
def api_user_orders():
    """Get user's orders"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        orders = OrderManager.get_user_orders(user_id)
        return jsonify({'success': True, 'data': orders})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/orders/<int:order_id>')
def api_order_detail(order_id):
    """Get order details"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        order = OrderManager.get_order(order_id)
        
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'})
        
        return jsonify({'success': True, 'data': order})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Rewards
# ============================================================
@flask_app.route('/api/rewards/daily', methods=['POST'])
def api_claim_daily():
    """Claim daily reward"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        success, message, points = RewardsManager.claim_daily_reward(user_id)
        return jsonify({'success': success, 'message': message, 'points': points})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/rewards/daily/status')
def api_daily_status():
    """Get daily reward status"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        status = RewardsManager.get_daily_reward_status(user_id)
        return jsonify({'success': True, 'data': status})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/rewards/wheel', methods=['POST'])
def api_spin_wheel():
    """Spin the wheel"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        success, message, result = RewardsManager.spin_wheel(user_id)
        return jsonify({'success': success, 'message': message, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/rewards/points/history')
def api_points_history():
    """Get points history"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        history = RewardsManager.get_points_history(user_id)
        return jsonify({'success': True, 'data': history})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/rewards/referral')
def api_referral_info():
    """Get referral information"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        info = RewardsManager.get_referral_info(user_id)
        return jsonify({'success': True, 'data': info})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Coupons
# ============================================================
@flask_app.route('/api/coupons/validate', methods=['POST'])
def api_validate_coupon():
    """Validate a coupon"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        code = data.get('code', '')
        amount = data.get('amount', 0)
        
        coupon = CouponManager.validate_coupon(code, user_id, amount)
        if coupon:
            return jsonify({'success': True, 'data': {
                'code': coupon['code'],
                'type': coupon['type'],
                'value': coupon['value'],
                'min_purchase': coupon['min_purchase']
            }})
        else:
            return jsonify({'success': False, 'message': 'Invalid or expired coupon'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Reviews
# ============================================================
@flask_app.route('/api/reviews', methods=['POST'])
def api_add_review():
    """Add a product review"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        product_id = data.get('product_id')
        rating = data.get('rating', 5)
        comment = data.get('comment', '')
        order_id = data.get('order_id')
        
        success = ProductManager.add_review(product_id, user_id, rating, comment, order_id)
        return jsonify({'success': success, 'message': 'Review submitted' if success else 'Failed to submit review'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Support
# ============================================================
@flask_app.route('/api/support/tickets', methods=['POST'])
def api_create_ticket():
    """Create support ticket"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        data = request.get_json()
        subject = data.get('subject', 'General Inquiry')
        message = data.get('message', '')
        
        success, msg, ticket_id = SupportManager.create_ticket(user_id, subject, message)
        
        if success and ticket_id:
            ticket = SupportManager.get_ticket(ticket_id)
            if ticket:
                notifier.notify_new_ticket(ticket)
        
        return jsonify({'success': success, 'message': msg, 'ticket_id': ticket_id})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/support/tickets')
def api_user_tickets():
    """Get user's tickets"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id:
            return jsonify({'success': False, 'message': 'Not authenticated'})
        
        tickets = SupportManager.get_user_tickets(user_id)
        return jsonify({'success': True, 'data': tickets})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ============================================================
# API ROUTES - Admin
# ============================================================
@flask_app.route('/api/admin/login', methods=['POST'])
def api_admin_login():
    """Admin login"""
    try:
        data = request.get_json()
        username = data.get('username', '')
        password = data.get('password', '')
        
        success, message, user = UserManager.authenticate(username, password)
        
        if success and (UserManager.is_admin(user['id']) or UserManager.is_developer(user['id'])):
            return jsonify({'success': True, 'message': 'Admin logged in', 'user': user})
        else:
            return jsonify({'success': False, 'message': 'Access denied'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/stats')
def api_admin_stats():
    """Get admin statistics"""
    try:
        user_id = request.headers.get('X-User-ID', type=int)
        if not user_id or not UserManager.is_admin(user_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        stats = SettingsManager.get_system_stats()
        return jsonify({'success': True, 'data': stats})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/users')
def api_admin_users():
    """Get all users (admin)"""
    try:
        admin_id = request.headers.get('X-User-ID', type=int)
        if not admin_id or not UserManager.is_admin(admin_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        search = request.args.get('search', '')
        limit = request.args.get('limit', 100, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        users = UserManager.get_all_users(limit, offset, search)
        return jsonify({'success': True, 'data': users, 'total': UserManager.get_user_count()})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/users/<int:user_id>', methods=['PUT', 'DELETE'])
def api_admin_user_action(user_id):
    """Admin user actions"""
    try:
        admin_id = request.headers.get('X-User-ID', type=int)
        if not admin_id or not UserManager.is_admin(admin_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        if request.method == 'DELETE':
            success = UserManager.delete_user(user_id)
            return jsonify({'success': success, 'message': 'User deleted' if success else 'Failed'})
        
        if request.method == 'PUT':
            data = request.get_json()
            action = data.get('action', '')
            
            if action == 'ban':
                UserManager.ban_user(user_id)
            elif action == 'unban':
                UserManager.unban_user(user_id)
            elif action == 'add_points':
                UserManager.add_points(user_id, data.get('points', 0), data.get('reason', 'manual'))
            elif action == 'deduct_points':
                UserManager.deduct_points(user_id, data.get('points', 0), data.get('reason', 'manual'))
            
            return jsonify({'success': True, 'message': 'Action completed'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/orders')
def api_admin_orders():
    """Get all orders (admin)"""
    try:
        admin_id = request.headers.get('X-User-ID', type=int)
        if not admin_id or not UserManager.is_admin(admin_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        status = request.args.get('status', '')
        orders = OrderManager.get_all_orders(status=status if status else None)
        return jsonify({'success': True, 'data': orders})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/orders/<int:order_id>', methods=['PUT'])
def api_admin_order_update(order_id):
    """Update order status (admin)"""
    try:
        admin_id = request.headers.get('X-User-ID', type=int)
        if not admin_id or not UserManager.is_admin(admin_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        data = request.get_json()
        status = data.get('status', '')
        notes = data.get('notes', '')
        
        success = OrderManager.update_order_status(order_id, status, notes)
        return jsonify({'success': success, 'message': 'Order updated' if success else 'Failed'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@flask_app.route('/api/admin/settings', methods=['GET', 'POST'])
def api_admin_settings():
    """Get/Update system settings (admin)"""
    try:
        admin_id = request.headers.get('X-User-ID', type=int)
        if not admin_id or not UserManager.is_admin(admin_id):
            return jsonify({'success': False, 'message': 'Access denied'})
        
        if request.method == 'GET':
            settings = SettingsManager.get_all_settings()
            return jsonify({'success': True, 'data': settings})
        
        if request.method == 'POST':
            data = request.get_json()
            for key, value in data.items():
                SettingsManager.update_setting(key, str(value))
            return jsonify({'success': True, 'message': 'Settings updated'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# Health check
@flask_app.route('/health')
def health_check():
    return jsonify({'status': 'ok', 'timestamp': datetime.now().isoformat()})
# ============================================================
# PAGE JAVASCRIPT
# ============================================================
PAGE_JS = """
// ============================================================
// Language Selection
// ============================================================
function selectLanguage(lang) {
    AppState.language = lang;
    localStorage.setItem('luxemart_lang', lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    
    // Update all text elements
    updateAllTexts();
    
    if (AppState.isLoggedIn) {
        navigateTo('home');
        loadHomePage();
    } else {
        navigateTo('login');
    }
}

function updateAllTexts() {
    // Update login page
    document.getElementById('signInTitle').textContent = t('login');
    document.getElementById('signInMessage').textContent = t('signInMessage');
    document.getElementById('usernameLabel').textContent = t('username');
    document.getElementById('passwordLabel').textContent = t('password');
    document.getElementById('loginBtn').textContent = t('login');
    document.getElementById('noAccountText').textContent = t('dontHaveAccount');
    document.getElementById('createAccountBtn').textContent = t('createAccount');
    document.getElementById('changeLangBtn').textContent = t('changeLanguage');
    
    // Update register page
    const regTitle = document.getElementById('registerTitle');
    if (regTitle) regTitle.textContent = t('register');
    const fullNameLabel = document.getElementById('fullNameLabel');
    if (fullNameLabel) fullNameLabel.textContent = t('fullName');
    const regUsernameLabel = document.getElementById('regUsernameLabel');
    if (regUsernameLabel) regUsernameLabel.textContent = t('username');
    const regPasswordLabel = document.getElementById('regPasswordLabel');
    if (regPasswordLabel) regPasswordLabel.textContent = t('password');
    const confirmPasswordLabel = document.getElementById('confirmPasswordLabel');
    if (confirmPasswordLabel) confirmPasswordLabel.textContent = t('confirmPassword');
    const referralLabel = document.getElementById('referralLabel');
    if (referralLabel) referralLabel.textContent = t('referralCode');
    const registerBtn = document.getElementById('registerBtn');
    if (registerBtn) registerBtn.textContent = t('register');
    const haveAccountText = document.getElementById('haveAccountText');
    if (haveAccountText) haveAccountText.textContent = t('alreadyHaveAccount');
    const signInBtn = document.getElementById('signInBtn');
    if (signInBtn) signInBtn.textContent = t('login');
    
    // Update navigation
    document.querySelectorAll('.nav-item span:last-child').forEach(span => {
        const page = span.parentElement.dataset.page;
        if (page && t(page)) span.textContent = t(page);
    });
}

// ============================================================
// Authentication
// ============================================================
async function handleLogin(event) {
    event.preventDefault();
    const username = document.getElementById('loginUsername').value;
    const password = document.getElementById('loginPassword').value;
    const errorDiv = document.getElementById('loginError');
    
    if (!username || !password) {
        errorDiv.textContent = t('requiredField');
        errorDiv.style.display = 'block';
        return;
    }
    
    // Get Telegram ID from URL or WebApp
    const urlParams = new URLSearchParams(window.location.search);
    const tgId = urlParams.get('tg_id') || window.Telegram?.WebApp?.initDataUnsafe?.user?.id || '0';
    
    const result = await apiCall('/api/auth/login', 'POST', {
        username: username,
        password: password,
        telegram_id: parseInt(tgId)
    });
    
    if (result.success) {
        AppState.user = result.user;
        AppState.isLoggedIn = true;
        localStorage.setItem('luxemart_user', JSON.stringify(result.user));
        showToast(t('welcome') + ' ' + (result.user.full_name || result.user.username), 'success');
        navigateTo('home');
        loadHomePage();
    } else {
        errorDiv.textContent = result.message || t('invalidCredentials');
        errorDiv.style.display = 'block';
    }
}

async function handleRegister(event) {
    event.preventDefault();
    const fullName = document.getElementById('regFullName').value;
    const username = document.getElementById('regUsername').value;
    const password = document.getElementById('regPassword').value;
    const confirmPassword = document.getElementById('regConfirmPassword').value;
    const referralCode = document.getElementById('regReferral').value;
    const errorDiv = document.getElementById('registerError');
    
    if (!username || !password || !confirmPassword) {
        errorDiv.textContent = t('requiredField');
        errorDiv.style.display = 'block';
        return;
    }
    
    if (password !== confirmPassword) {
        errorDiv.textContent = t('passwordMismatch');
        errorDiv.style.display = 'block';
        return;
    }
    
    const urlParams = new URLSearchParams(window.location.search);
    const tgId = urlParams.get('tg_id') || window.Telegram?.WebApp?.initDataUnsafe?.user?.id || Date.now();
    
    const result = await apiCall('/api/auth/register', 'POST', {
        full_name: fullName,
        username: username,
        password: password,
        referral_code: referralCode,
        telegram_id: parseInt(tgId),
        language: AppState.language
    });
    
    if (result.success) {
        showToast(t('success'), 'success');
        navigateTo('login');
        document.getElementById('loginUsername').value = username;
    } else {
        errorDiv.textContent = result.message || t('error');
        errorDiv.style.display = 'block';
    }
}

function handleLogout() {
    AppState.user = null;
    AppState.isLoggedIn = false;
    localStorage.removeItem('luxemart_user');
    navigateTo('login');
    showToast(t('logout'), 'info');
}

// ============================================================
// Store Pages
// ============================================================
async function loadStore(categoryId) {
    const productsContainer = document.getElementById('storeProducts');
    if (!productsContainer) return;
    
    productsContainer.innerHTML = '<div style="text-align:center;padding:40px;grid-column:1/-1;"><div class="loading-spinner" style="width:30px;height:30px;border:3px solid var(--surface);border-top-color:var(--primary);border-radius:50%;animation:spin 0.8s linear infinite;margin:0 auto 16px;"></div><p>' + t('loading') + '</p></div>';
    
    // Load categories for filter
    const catResult = await apiCall('/api/categories');
    if (catResult.success) {
        const catFilters = document.getElementById('categoryFilters');
        let catHtml = '<button class="btn btn-sm btn-primary" onclick="filterByCategory(null)">' + t('viewAll') + '</button>';
        catResult.data.forEach(cat => {
            catHtml += `<button class="btn btn-sm btn-secondary" onclick="filterByCategory(${cat.id})">${AppState.language === 'ar' ? (cat.name_ar || cat.name) : cat.name}</button>`;
        });
        catFilters.innerHTML = catHtml;
    }
    
    let url = '/api/products?limit=50';
    if (categoryId) url += '&category_id=' + categoryId;
    
    const result = await apiCall(url);
    if (result.success) {
        if (result.data.length === 0) {
            productsContainer.innerHTML = '<div class="empty-state" style="grid-column:1/-1;"><div class="empty-icon">&#128722;</div><p class="empty-text">' + t('noResults') + '</p></div>';
        } else {
            productsContainer.innerHTML = result.data.map(p => renderProductCard(p)).join('');
        }
    }
}

function filterByCategory(categoryId) {
    document.querySelectorAll('#categoryFilters button').forEach(btn => btn.className = 'btn btn-sm btn-secondary');
    if (categoryId) {
        event.target.className = 'btn btn-sm btn-primary';
    } else {
        document.querySelector('#categoryFilters button').className = 'btn btn-sm btn-primary';
    }
    loadStore(categoryId);
}

async function searchStoreProducts(query) {
    if (query.length < 2) {
        loadStore();
        return;
    }
    const result = await apiCall('/api/products/search?q=' + encodeURIComponent(query));
    const container = document.getElementById('storeProducts');
    if (result.success) {
        container.innerHTML = result.data.length > 0 ? 
            result.data.map(p => renderProductCard(p)).join('') :
            '<div class="empty-state" style="grid-column:1/-1;"><p class="empty-text">' + t('noResults') + '</p></div>';
    }
}

// ============================================================
// Cart
// ============================================================
async function loadCart() {
    const container = document.getElementById('cartContent');
    if (!container) return;
    
    if (!AppState.isLoggedIn) {
        container.innerHTML = '<div class="empty-state"><div class="empty-icon">&#128722;</div><p class="empty-text">' + t('signInMessage') + '</p><button class="btn btn-primary" onclick="navigateTo(\'login\')">' + t('login') + '</button></div>';
        return;
    }
    
    const result = await apiCall('/api/cart');
    if (result.success) {
        if (result.data.length === 0) {
            container.innerHTML = '<div class="empty-state"><div class="empty-icon">&#128722;</div><p class="empty-text">' + t('emptyCart') + '</p><button class="btn btn-primary" onclick="navigateTo(\'store\')">' + t('startShopping') + '</button></div>';
        } else {
            let html = '';
            result.data.forEach(item => {
                const price = item.old_price && item.old_price < item.price ? item.old_price : item.price;
                html += `
                    <div class="card" style="margin-bottom:12px;display:flex;gap:12px;align-items:center;">
                        <div style="width:60px;height:60px;background:var(--gradient-1);border-radius:var(--radius);display:flex;align-items:center;justify-content:center;font-weight:700;color:white;flex-shrink:0;">${(item.name||'P').charAt(0)}</div>
                        <div style="flex:1;">
                            <div style="font-weight:600;">${item.name}</div>
                            <div style="color:var(--primary);font-weight:700;">${formatCurrency(price)}</div>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;">
                            <button class="btn btn-sm btn-secondary" onclick="updateCartQty(${item.product_id}, ${item.quantity - 1})">-</button>
                            <span>${item.quantity}</span>
                            <button class="btn btn-sm btn-secondary" onclick="updateCartQty(${item.product_id}, ${item.quantity + 1})">+</button>
                        </div>
                        <button class="btn btn-sm btn-secondary" onclick="removeFromCart(${item.product_id})" style="color:var(--error);">&#10005;</button>
                    </div>
                `;
            });
            
            html += `
                <div class="card" style="margin-top:16px;">
                    <div style="display:flex;justify-content:space-between;margin-bottom:8px;">
                        <span>${t('total')}:</span>
                        <span style="font-weight:700;font-size:var(--font-lg);">${formatCurrency(result.total)}</span>
                    </div>
                    <div class="form-group">
                        <label class="form-label">${t('couponCode')}</label>
                        <div style="display:flex;gap:8px;">
                            <input type="text" class="form-input" id="couponInput" placeholder="${t('couponCode')}">
                            <button class="btn btn-secondary" onclick="applyCoupon()">${t('apply')}</button>
                        </div>
                    </div>
                    <div id="couponResult" style="margin-bottom:8px;font-size:var(--font-sm);"></div>
                    <button class="btn btn-primary btn-block btn-lg" onclick="checkout()">${t('checkout')}</button>
                </div>
            `;
            container.innerHTML = html;
        }
    }
}

async function updateCartQty(productId, quantity) {
    if (quantity <= 0) {
        await removeFromCart(productId);
        return;
    }
    await apiCall('/api/cart/add', 'POST', { product_id: productId, quantity: quantity });
    loadCart();
    updateCartCount();
}

async function removeFromCart(productId) {
    await apiCall('/api/cart/remove', 'POST', { product_id: productId });
    loadCart();
    updateCartCount();
    showToast('Removed from cart', 'info');
}

let appliedCoupon = null;
async function applyCoupon() {
    const code = document.getElementById('couponInput').value;
    if (!code) return;
    
    const cartResult = await apiCall('/api/cart');
    const result = await apiCall('/api/coupons/validate', 'POST', {
        code: code,
        amount: cartResult.total || 0
    });
    
    const resultDiv = document.getElementById('couponResult');
    if (result.success) {
        appliedCoupon = result.data;
        resultDiv.innerHTML = '<span style="color:var(--success);">Coupon applied: ' + 
            (result.data.type === 'percentage' ? result.data.value + '%' : formatCurrency(result.data.value)) + 
            ' discount</span>';
    } else {
        appliedCoupon = null;
        resultDiv.innerHTML = '<span style="color:var(--error);">' + (result.message || 'Invalid coupon') + '</span>';
    }
}

async function checkout() {
    if (!confirm(t('areYouSure'))) return;
    
    const result = await apiCall('/api/orders', 'POST', {
        coupon_code: appliedCoupon ? appliedCoupon.code : '',
        points_to_use: 0,
        payment_method: 'manual'
    });
    
    if (result.success) {
        showToast(t('orderCreated'), 'success');
        loadCart();
        updateCartCount();
        navigateTo('orders');
        loadOrders();
    } else {
        showToast(result.message || t('error'), 'error');
    }
}

// ============================================================
// Orders
// ============================================================
async function loadOrders() {
    const container = document.getElementById('ordersList');
    if (!container) return;
    
    if (!AppState.isLoggedIn) {
        container.innerHTML = '<div class="empty-state"><p class="empty-text">' + t('signInMessage') + '</p></div>';
        return;
    }
    
    const result = await apiCall('/api/orders/user');
    if (result.success) {
        if (result.data.length === 0) {
            container.innerHTML = '<div class="empty-state"><div class="empty-icon">&#128196;</div><p class="empty-text">' + t('noOrders') + '</p></div>';
        } else {
            let html = '';
            result.data.forEach(order => {
                const statusClass = order.status === 'completed' ? 'var(--success)' : 
                                   order.status === 'cancelled' ? 'var(--error)' : 'var(--warning)';
                html += `
                    <div class="card" style="margin-bottom:12px;cursor:pointer;" onclick="viewOrderDetail(${order.id})">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div>
                                <div style="font-weight:600;font-size:var(--font-sm);">${order.order_number}</div>
                                <div style="color:var(--text-muted);font-size:var(--font-xs);">${order.created_at}</div>
                            </div>
                            <div style="text-align:right;">
                                <div style="font-weight:700;color:var(--primary);">${formatCurrency(order.total_amount)}</div>
                                <span class="badge" style="background:${statusClass};color:white;">${t(order.status) || order.status}</span>
                            </div>
                        </div>
                    </div>
                `;
            });
            container.innerHTML = html;
        }
    }
}

async function viewOrderDetail(orderId) {
    const result = await apiCall('/api/orders/' + orderId);
    if (result.success) {
        const order = result.data;
        let itemsHtml = '';
        if (order.items) {
            order.items.forEach(item => {
                itemsHtml += `
                    <div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--card-border);">
                        <span>${item.product_name} x${item.quantity}</span>
                        <span>${formatCurrency(item.total_price)}</span>
                    </div>
                `;
            });
        }
        
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.onclick = function(e) { if (e.target === modal) modal.remove(); };
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <div class="modal-title">${t('orderNumber')}: ${order.order_number}</div>
                    <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">&#10005;</button>
                </div>
                <p style="color:var(--text-muted);font-size:var(--font-sm);">${order.created_at}</p>
                <span class="badge" style="background:var(--primary);margin:8px 0;">${t(order.status) || order.status}</span>
                ${itemsHtml}
                <div style="display:flex;justify-content:space-between;font-weight:700;margin-top:12px;font-size:var(--font-lg);">
                    <span>${t('total')}:</span>
                    <span>${formatCurrency(order.total_amount)}</span>
                </div>
                ${order.delivery_data ? `<div class="card" style="margin-top:12px;background:var(--bg-light);"><p style="font-weight:600;">Delivery Data:</p><p>${order.delivery_data}</p></div>` : ''}
            </div>
        `;
        document.body.appendChild(modal);
    }
}

// ============================================================
// Rewards
// ============================================================
async function loadRewards() {
    if (!AppState.isLoggedIn) return;
    
    // Load points balance
    const userResult = await apiCall('/api/auth/login', 'POST', {
        username: AppState.user.username,
        password: ''
    });
    
    if (AppState.user) {
        document.getElementById('pointsBalance').textContent = formatNumber(AppState.user.points || 0);
    }
    
    // Daily reward status
    const dailyStatus = await apiCall('/api/rewards/daily/status');
    if (dailyStatus.success) {
        const btn = document.getElementById('dailyRewardBtn');
        const timer = document.getElementById('dailyRewardTimer');
        if (dailyStatus.data.claimed_today) {
            btn.textContent = t('claimed');
            btn.disabled = true;
            btn.style.opacity = '0.5';
            if (dailyStatus.data.seconds_until_next > 0) {
                timer.style.display = 'block';
                startDailyTimer(dailyStatus.data.seconds_until_next);
            }
        } else {
            btn.textContent = t('claim') + ' +' + dailyStatus.data.reward_amount;
            btn.disabled = false;
            btn.style.opacity = '1';
        }
    }
    
    // Referral info
    const refResult = await apiCall('/api/rewards/referral');
    if (refResult.success) {
        document.getElementById('referralLink').value = 'https://t.me/YourBot?start=' + refResult.data.referral_code;
        document.getElementById('referralCount').textContent = refResult.data.referral_count;
        document.getElementById('referralReward').textContent = refResult.data.referral_reward;
    }
    
    // Points history
    const historyResult = await apiCall('/api/rewards/points/history');
    if (historyResult.success) {
        let html = '';
        historyResult.data.forEach(h => {
            const isPositive = h.points > 0;
            html += `
                <div style="display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid var(--card-border);">
                    <div>
                        <span style="font-size:var(--font-sm);">${h.reason}</span>
                        <div style="font-size:var(--font-xs);color:var(--text-muted);">${h.created_at}</div>
                    </div>
                    <span style="color:${isPositive ? 'var(--success)' : 'var(--error)'};font-weight:600;">
                        ${isPositive ? '+' : ''}${h.points}
                    </span>
                </div>
            `;
        });
        document.getElementById('pointsHistoryList').innerHTML = html || '<p style="color:var(--text-muted);text-align:center;">No history</p>';
    }
    
    // Wheel
    drawWheel();
    const spinsToday = await apiCall('/api/rewards/wheel', 'POST');
    const remaining = 3 - (spinsToday.data?.spins_remaining !== undefined ? (2 - spinsToday.data.spins_remaining) : 0);
    document.getElementById('spinsRemaining').textContent = Math.max(0, remaining) + ' ' + t('spinsLeft');
}

let dailyTimerInterval;
function startDailyTimer(seconds) {
    clearInterval(dailyTimerInterval);
    const timer = document.getElementById('dailyRewardTimer');
    dailyTimerInterval = setInterval(() => {
        if (seconds <= 0) {
            clearInterval(dailyTimerInterval);
            timer.style.display = 'none';
            loadRewards();
            return;
        }
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = seconds % 60;
        timer.innerHTML = `<span class="timer">${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}</span>`;
        seconds--;
    }, 1000);
}

async function claimDailyReward() {
    const result = await apiCall('/api/rewards/daily', 'POST');
    if (result.success) {
        showToast('+' + result.points + ' ' + t('points'), 'success');
        loadRewards();
    } else {
        showToast(result.message || t('error'), 'error');
    }
}

// Wheel of Fortune
function drawWheel() {
    const canvas = document.getElementById('wheelCanvas');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;
    const radius = 130;
    
    const segments = ['100', '50', '25', '10', '5', 'C', '200', '0'];
    const colors = ['#6C5CE7', '#A29BFE', '#FD79A8', '#FFD740', '#00E676', '#448AFF', '#FF5252', '#707088'];
    const anglePerSegment = (2 * Math.PI) / segments.length;
    
    segments.forEach((segment, i) => {
        const startAngle = i * anglePerSegment;
        const endAngle = startAngle + anglePerSegment;
        
        ctx.beginPath();
        ctx.moveTo(centerX, centerY);
        ctx.arc(centerX, centerY, radius, startAngle, endAngle);
        ctx.closePath();
        ctx.fillStyle = colors[i];
        ctx.fill();
        ctx.strokeStyle = '#1A1A2E';
        ctx.lineWidth = 2;
        ctx.stroke();
        
        // Text
        ctx.save();
        ctx.translate(centerX, centerY);
        ctx.rotate(startAngle + anglePerSegment / 2);
        ctx.textAlign = 'center';
        ctx.fillStyle = '#FFFFFF';
        ctx.font = 'bold 14px Segoe UI';
        ctx.fillText(segment, radius * 0.65, 5);
        ctx.restore();
    });
    
    // Center circle
    ctx.beginPath();
    ctx.arc(centerX, centerY, 25, 0, 2 * Math.PI);
    ctx.fillStyle = '#6C5CE7';
    ctx.fill();
}

async function spinWheel() {
    const result = await apiCall('/api/rewards/wheel', 'POST');
    if (result.success) {
        const canvas = document.getElementById('wheelCanvas');
        const spins = Math.random() * 5 + 5;
        const degrees = spins * 360 + Math.random() * 360;
        canvas.style.transform = `rotate(${degrees}deg)`;
        
        setTimeout(() => {
            showToast(result.data.prize_name + '!', 'success');
            loadRewards();
        }, 4000);
    } else {
        showToast(result.message || t('error'), 'error');
    }
}

function copyReferralLink() {
    const input = document.getElementById('referralLink');
    input.select();
    document.execCommand('copy');
    showToast(t('copied'), 'success');
}

// ============================================================
// Account
// ============================================================
function loadAccount() {
    if (!AppState.isLoggedIn || !AppState.user) {
        navigateTo('login');
        return;
    }
    
    const user = AppState.user;
    document.getElementById('avatarInitial').textContent = (user.full_name || user.username || 'U').charAt(0).toUpperCase();
    document.getElementById('accountName').textContent = user.full_name || user.username;
    document.getElementById('accountUsername').textContent = '@' + user.username;
    document.getElementById('accountLevel').textContent = user.level || 1;
    document.getElementById('accountPoints').textContent = formatNumber(user.points || 0);
    document.getElementById('currentLangDisplay').textContent = AppState.language.toUpperCase();
}

// ============================================================
// Support
// ============================================================
function openSupportModal() {
    const modal = document.createElement('div');
    modal.className = 'modal-overlay';
    modal.onclick = function(e) { if (e.target === modal) modal.remove(); };
    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <div class="modal-title">${t('contactSupport')}</div>
                <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">&#10005;</button>
            </div>
            <form onsubmit="submitSupport(event)">
                <div class="form-group">
                    <label class="form-label">${t('subject')}</label>
                    <input type="text" class="form-input" id="supportSubject" required>
                </div>
                <div class="form-group">
                    <label class="form-label">${t('message')}</label>
                    <textarea class="form-input" id="supportMessage" rows="4" required></textarea>
                </div>
                <button type="submit" class="btn btn-primary btn-block">${t('sendMessage')}</button>
            </form>
        </div>
    `;
    document.body.appendChild(modal);
}

async function submitSupport(event) {
    event.preventDefault();
    const subject = document.getElementById('supportSubject').value;
    const message = document.getElementById('supportMessage').value;
    
    const result = await apiCall('/api/support/tickets', 'POST', {
        subject: subject,
        message: message
    });
    
    if (result.success) {
        showToast(t('messageSent'), 'success');
        document.querySelector('.modal-overlay').remove();
    } else {
        showToast(result.message || t('error'), 'error');
    }
}

// ============================================================
// Admin
// ============================================================
let isAdminLoggedIn = false;

async function adminLogin(event) {
    event.preventDefault();
    const username = document.getElementById('adminUsername').value;
    const password = document.getElementById('adminPassword').value;
    
    const result = await apiCall('/api/admin/login', 'POST', {
        username: username,
        password: password
    });
    
    if (result.success) {
        isAdminLoggedIn = true;
        document.getElementById('adminLoginForm').style.display = 'none';
        document.getElementById('adminDashboard').style.display = 'block';
        loadAdminStats();
        showToast('Admin access granted', 'success');
    } else {
        document.getElementById('adminLoginError').textContent = result.message || 'Access denied';
        document.getElementById('adminLoginError').style.display = 'block';
    }
}

function adminLogout() {
    isAdminLoggedIn = false;
    document.getElementById('adminLoginForm').style.display = 'block';
    document.getElementById('adminDashboard').style.display = 'none';
    document.getElementById('adminSectionContent').innerHTML = '';
}

async function loadAdminStats() {
    const result = await apiCall('/api/admin/stats');
    if (result.success) {
        const stats = result.data;
        document.getElementById('adminStats').innerHTML = `
            <div class="stat-card"><div class="stat-value">${formatNumber(stats.total_users)}</div><div class="stat-label">Users</div></div>
            <div class="stat-card"><div class="stat-value">${formatNumber(stats.total_orders)}</div><div class="stat-label">Orders</div></div>
            <div class="stat-card"><div class="stat-value">${formatCurrency(stats.total_sales)}</div><div class="stat-label">Sales</div></div>
            <div class="stat-card"><div class="stat-value">${formatNumber(stats.total_products)}</div><div class="stat-label">Products</div></div>
        `;
    }
}

async function showAdminSection(section) {
    const content = document.getElementById('adminSectionContent');
    content.innerHTML = '<p style="text-align:center;padding:20px;">' + t('loading') + '</p>';
    
    switch(section) {
        case 'users':
            const usersResult = await apiCall('/api/admin/users?limit=50');
            if (usersResult.success) {
                let html = '<h4>Users (' + usersResult.total + ')</h4><div class="table-container"><table><tr><th>ID</th><th>Name</th><th>Username</th><th>Points</th><th>Orders</th><th>Actions</th></tr>';
                usersResult.data.forEach(u => {
                    html += `<tr>
                        <td>${u.id}</td>
                        <td>${u.full_name || '-'}</td>
                        <td>@${u.username}</td>
                        <td>${u.points}</td>
                        <td>${u.total_orders}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="adminUserAction(${u.id}, 'ban')">${u.is_banned ? 'Unban' : 'Ban'}</button>
                        </td>
                    </tr>`;
                });
                html += '</table></div>';
                content.innerHTML = html;
            }
            break;
            
        case 'orders':
            const ordersResult = await apiCall('/api/admin/orders');
            if (ordersResult.success) {
                let html = '<h4>Orders</h4><div class="table-container"><table><tr><th>Order #</th><th>User</th><th>Total</th><th>Status</th><th>Actions</th></tr>';
                ordersResult.data.forEach(o => {
                    html += `<tr>
                        <td>${o.order_number}</td>
                        <td>${o.username || o.full_name || '-'}</td>
                        <td>${formatCurrency(o.total_amount)}</td>
                        <td><span class="badge" style="background:var(--primary);">${o.status}</span></td>
                        <td>
                            <select onchange="updateOrderStatus(${o.id}, this.value)" style="padding:4px;background:var(--bg-light);color:var(--text);border:1px solid var(--card-border);border-radius:4px;">
                                <option value="">Change...</option>
                                <option value="processing">Processing</option>
                                <option value="completed">Completed</option>
                                <option value="cancelled">Cancelled</option>
                            </select>
                        </td>
                    </tr>`;
                });
                html += '</table></div>';
                content.innerHTML = html;
            }
            break;
            
        case 'settings':
            const settingsResult = await apiCall('/api/admin/settings');
            if (settingsResult.success) {
                let html = '<h4>System Settings</h4><form onsubmit="saveAdminSettings(event)">';
                const settings = settingsResult.data;
                const importantKeys = ['store_name', 'store_description', 'store_currency', 'registration_enabled', 'points_daily_reward', 'points_referral_reward', 'maintenance_mode'];
                importantKeys.forEach(key => {
                    const value = settings[key] || '';
                    html += `
                        <div class="form-group">
                            <label class="form-label">${key}</label>
                            <input type="text" class="form-input" name="${key}" value="${value}">
                        </div>
                    `;
                });
                html += '<button type="submit" class="btn btn-primary btn-block">' + t('save') + '</button></form>';
                content.innerHTML = html;
            }
            break;
            
        case 'broadcast':
            content.innerHTML = `
                <h4>Broadcast Message</h4>
                <form onsubmit="sendBroadcast(event)">
                    <div class="form-group">
                        <label class="form-label">Message</label>
                        <textarea class="form-input" id="broadcastMessage" rows="4" required></textarea>
                    </div>
                    <button type="submit" class="btn btn-primary btn-block">Send to All Users</button>
                </form>
                <div id="broadcastResult" style="margin-top:12px;"></div>
            `;
            break;
            
        case 'tickets':
            content.innerHTML = '<h4>Support Tickets</h4><p style="color:var(--text-muted);">Ticket management coming soon...</p>';
            break;
            
        case 'logs':
            content.innerHTML = '<h4>System Logs</h4><p style="color:var(--text-muted);">Logs display coming soon...</p>';
            break;
            
        default:
            content.innerHTML = '<p style="color:var(--text-muted);text-align:center;">Section under development</p>';
    }
}

async function adminUserAction(userId, action) {
    await apiCall('/api/admin/users/' + userId, 'PUT', { action: action });
    showAdminSection('users');
}

async function updateOrderStatus(orderId, status) {
    if (!status) return;
    await apiCall('/api/admin/orders/' + orderId, 'PUT', { status: status });
    showToast('Order updated', 'success');
    showAdminSection('orders');
}

async function saveAdminSettings(event) {
    event.preventDefault();
    const formData = new FormData(event.target);
    const data = {};
    formData.forEach((value, key) => data[key] = value);
    await apiCall('/api/admin/settings', 'POST', data);
    showToast('Settings saved', 'success');
}

async function sendBroadcast(event) {
    event.preventDefault();
    const message = document.getElementById('broadcastMessage').value;
    document.getElementById('broadcastResult').innerHTML = '<p style="color:var(--warning);">Broadcasting...</p>';
    // Broadcast via bot (handled in bot section)
    showToast('Broadcast initiated', 'info');
}

// ============================================================
// Navigation & Init
// ============================================================
function toggleSideMenu() {
    // Simple toggle - navigate to account
    navigateTo('account');
    loadAccount();
}

// Override navigateTo to handle page-specific loading
const originalNavigateTo = navigateTo;
navigateTo = function(page) {
    originalNavigateTo(page);
    
    switch(page) {
        case 'home':
            loadHomePage();
            break;
        case 'store':
            loadStore();
            break;
        case 'cart':
            loadCart();
            break;
        case 'orders':
            loadOrders();
            break;
        case 'rewards':
            loadRewards();
            break;
        case 'account':
            loadAccount();
            break;
    }
};

// Initialize Telegram WebApp if available
if (window.Telegram && window.Telegram.WebApp) {
    window.Telegram.WebApp.ready();
    window.Telegram.WebApp.expand();
}
"""

# ============================================================
# TELEGRAM BOT SETUP
# ============================================================
try:
    bot = telebot.TeleBot(TOKEN, parse_mode='HTML')
    notifier.set_bot(bot)
    logger.info("Telegram Bot initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Telegram Bot: {e}")
    bot = None

# ============================================================
# TELEGRAM BOT HANDLERS
# ============================================================
if bot:
    @bot.message_handler(commands=['start'])
    def cmd_start(message):
        """Handle /start command"""
        try:
            user = message.from_user
            telegram_id = user.id
            
            # Check referral
            referral_code = None
            args = message.text.split()
            if len(args) > 1:
                referral_code = args[1]
            
            # Check if user exists
            existing_user = UserManager.get_user_by_telegram_id(telegram_id)
            
            if existing_user:
                # Existing user - show main menu
                show_main_menu(message.chat.id, existing_user)
            else:
                # New user - check registration status
                if SettingsManager.get_bool_setting('registration_enabled', True):
                    # Send Web App link for registration
                    webapp_url = f"http://{WEB_HOST}:{WEB_PORT}/?tg_id={telegram_id}"
                    if referral_code:
                        webapp_url += f"&ref={referral_code}"
                    
                    markup = tb_types.InlineKeyboardMarkup()
                    markup.add(tb_types.InlineKeyboardButton(
                        "Open Store", 
                        web_app=tb_types.WebAppInfo(url=webapp_url)
                    ))
                    
                    bot.send_message(
                        message.chat.id,
                        f"Welcome to {db.get_setting('store_name', 'LUXEMART PRO')}!\n\n"
                        "Click the button below to open the store and create your account.",
                        reply_markup=markup
                    )
                else:
                    bot.send_message(
                        message.chat.id,
                        "Registration is currently closed. Please try again later."
                    )
        except Exception as e:
            logger.error(f"Error in cmd_start: {e}")
            bot.send_message(message.chat.id, "An error occurred. Please try again.")
    
    @bot.message_handler(commands=['admin'])
    def cmd_admin(message):
        """Handle /admin command"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                bot.send_message(message.chat.id, "Access denied.")
                return
            
            webapp_url = f"http://{WEB_HOST}:{WEB_PORT}/?tg_id={telegram_id}&admin=1"
            
            markup = tb_types.InlineKeyboardMarkup()
            markup.add(tb_types.InlineKeyboardButton(
                "Open Admin Panel",
                web_app=tb_types.WebAppInfo(url=webapp_url)
            ))
            
            bot.send_message(
                message.chat.id,
                "Admin Panel Access",
                reply_markup=markup
            )
        except Exception as e:
            logger.error(f"Error in cmd_admin: {e}")
    
    @bot.message_handler(commands=['stats'])
    def cmd_stats(message):
        """Handle /stats command - show system statistics"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            stats = SettingsManager.get_system_stats()
            
            stats_msg = f"""
<b>System Statistics</b>

Users: {stats.get('total_users', 0)}
Active Today: {stats.get('active_users_today', 0)}
New Today: {stats.get('new_users_today', 0)}

Orders: {stats.get('total_orders', 0)}
Pending: {stats.get('pending_orders', 0)}
Completed: {stats.get('completed_orders', 0)}

Sales: ${stats.get('total_sales', 0):.2f}
Today: ${stats.get('sales_today', 0):.2f}

Products: {stats.get('total_products', 0)}
Points Distributed: {stats.get('total_points_distributed', 0)}
Referrals: {stats.get('total_referrals', 0)}
Open Tickets: {stats.get('open_tickets', 0)}
            """
            
            bot.send_message(message.chat.id, stats_msg.strip())
        except Exception as e:
            logger.error(f"Error in cmd_stats: {e}")
    
    @bot.message_handler(commands=['broadcast'])
    def cmd_broadcast(message):
        """Handle /broadcast command"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            msg = bot.send_message(
                message.chat.id,
                "Send me the message you want to broadcast to all users.\n"
                "Send /cancel to cancel."
            )
            bot.register_next_step_handler(msg, process_broadcast)
        except Exception as e:
            logger.error(f"Error in cmd_broadcast: {e}")
    
    def process_broadcast(message):
        """Process broadcast message"""
        try:
            if message.text == '/cancel':
                bot.send_message(message.chat.id, "Broadcast cancelled.")
                return
            
            users = UserManager.get_all_users(limit=10000)
            sent = 0
            failed = 0
            
            for user in users:
                try:
                    bot.send_message(user['telegram_id'], message.text)
                    sent += 1
                except:
                    failed += 1
                time.sleep(0.05)  # Rate limit protection
            
            # Save broadcast history
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO broadcast_history (message_type, content, target_count, sent_count, failed_count)
                    VALUES ('text', ?, ?, ?, ?)
                ''', (message.text, len(users), sent, failed))
            
            bot.send_message(
                message.chat.id,
                f"Broadcast completed!\n\n"
                f"Sent: {sent}\n"
                f"Failed: {failed}\n"
                f"Total users: {len(users)}"
            )
        except Exception as e:
            logger.error(f"Error in process_broadcast: {e}")
    
    @bot.message_handler(commands=['addpoints'])
    def cmd_add_points(message):
        """Handle /addpoints command - add points to user"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            args = message.text.split()
            if len(args) < 3:
                bot.send_message(message.chat.id, "Usage: /addpoints <user_id> <points>")
                return
            
            user_id = int(args[1])
            points = int(args[2])
            
            if UserManager.add_points(user_id, points, 'admin_manual'):
                bot.send_message(message.chat.id, f"Added {points} points to user {user_id}")
            else:
                bot.send_message(message.chat.id, "Failed to add points.")
        except Exception as e:
            logger.error(f"Error in cmd_add_points: {e}")
    
    @bot.message_handler(commands=['userinfo'])
    def cmd_user_info(message):
        """Handle /userinfo command - get user info"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            args = message.text.split()
            if len(args) < 2:
                bot.send_message(message.chat.id, "Usage: /userinfo <user_id or username>")
                return
            
            search = args[1]
            user = None
            
            if search.isdigit():
                user = UserManager.get_user_by_id(int(search))
                if not user:
                    user = UserManager.get_user_by_telegram_id(int(search))
            else:
                with db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("SELECT * FROM users WHERE username = ?", (search,))
                    row = cursor.fetchone()
                    if row:
                        user = dict(row)
            
            if user:
                info_msg = f"""
<b>User Information</b>

ID: {user['id']}
Name: {user['full_name'] or 'N/A'}
Username: @{user['username']}
Telegram ID: {user['telegram_id']}
Points: {user['points']}
Level: {user['level']}
Orders: {user['total_orders']}
Spent: ${user['total_spent']:.2f}
Referrals: {user['referral_count']}
Banned: {'Yes' if user['is_banned'] else 'No'}
VIP: {'Yes' if user['is_vip'] else 'No'}
Registered: {user['created_at']}
Last Login: {user['last_login'] or 'Never'}
                """
                bot.send_message(message.chat.id, info_msg.strip())
            else:
                bot.send_message(message.chat.id, "User not found.")
        except Exception as e:
            logger.error(f"Error in cmd_user_info: {e}")
    
    @bot.message_handler(commands=['ban'])
    def cmd_ban(message):
        """Handle /ban command"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            args = message.text.split()
            if len(args) < 2:
                bot.send_message(message.chat.id, "Usage: /ban <user_id>")
                return
            
            user_id = int(args[1])
            if UserManager.ban_user(user_id):
                bot.send_message(message.chat.id, f"User {user_id} has been banned.")
            else:
                bot.send_message(message.chat.id, "Failed to ban user.")
        except Exception as e:
            logger.error(f"Error in cmd_ban: {e}")
    
    @bot.message_handler(commands=['unban'])
    def cmd_unban(message):
        """Handle /unban command"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            args = message.text.split()
            if len(args) < 2:
                bot.send_message(message.chat.id, "Usage: /unban <user_id>")
                return
            
            user_id = int(args[1])
            if UserManager.unban_user(user_id):
                bot.send_message(message.chat.id, f"User {user_id} has been unbanned.")
            else:
                bot.send_message(message.chat.id, "Failed to unban user.")
        except Exception as e:
            logger.error(f"Error in cmd_unban: {e}")
    
    @bot.message_handler(commands=['settings'])
    def cmd_settings(message):
        """Handle /settings command - show current settings"""
        try:
            telegram_id = message.from_user.id
            
            if not UserManager.is_admin(telegram_id) and not UserManager.is_developer(telegram_id):
                return
            
            settings = SettingsManager.get_all_settings()
            features = SettingsManager.get_feature_toggles()
            
            msg = "<b>Current Settings:</b>\n\n"
            for key, value in settings.items():
                if key in ['store_name', 'store_currency', 'registration_enabled', 
                          'maintenance_mode', 'points_daily_reward', 'points_referral_reward']:
                    msg += f"{key}: {value}\n"
            
            msg += "\n<b>Features:</b>\n"
            for key, value in features.items():
                msg += f"{key}: {'ON' if value else 'OFF'}\n"
            
            bot.send_message(message.chat.id, msg.strip())
        except Exception as e:
            logger.error(f"Error in cmd_settings: {e}")
    
    @bot.message_handler(func=lambda m: True)
    def handle_all_messages(message):
        """Handle all other messages"""
        try:
            telegram_id = message.from_user.id
            user = UserManager.get_user_by_telegram_id(telegram_id)
            
            if not user:
                # Send registration link
                webapp_url = f"https://market-bot-production-f121.up.railway.app/?tg_id={telegram_id}"
                markup = tb_types.InlineKeyboardMarkup()
                markup.add(tb_types.InlineKeyboardButton(
                    "Open Store",
                    web_app=tb_types.WebAppInfo(url=webapp_url)
                ))
                bot.send_message(
                    message.chat.id,
                    "Welcome! Please open the store to get started.",
                    reply_markup=markup
                )
                return
            
            show_main_menu(message.chat.id, user)
        except Exception as e:
            logger.error(f"Error handling message: {e}")
    
    def show_main_menu(chat_id, user):
        """Show main menu keyboard"""
        store_name = db.get_setting('store_name', 'LUXEMART PRO')
        webapp_url = f"https://market-bot-production-f121.up.railway.app/?tg_id={user['telegram_id']}"
        
        markup = tb_types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
        
        btn_store = tb_types.KeyboardButton("Store")
        btn_account = tb_types.KeyboardButton("My Account")
        btn_rewards = tb_types.KeyboardButton("Rewards")
        btn_webapp = tb_types.KeyboardButton("Open Web App", web_app=tb_types.WebAppInfo(url=webapp_url))
        
        markup.add(btn_webapp)
        markup.add(btn_store, btn_account)
        markup.add(btn_rewards)
        
        if UserManager.is_admin(user['id']) or UserManager.is_developer(user['id']):
            admin_url = f"https://market-bot-production-f121.up.railway.app/?tg_id={user['telegram_id']}&admin=1"
            btn_admin = tb_types.KeyboardButton("Admin Panel", web_app=tb_types.WebAppInfo(url=admin_url))
            markup.add(btn_admin)
        
        bot.send_message(
            chat_id,
            f"Welcome back, {user['full_name'] or user['username']}!\n\n"
            f"Points: {user['points']} | Level: {user['level']}",
            reply_markup=markup
        )

# ============================================================
# WEB SERVER LAUNCH
# ============================================================
def run_web_server():
    """Run Flask web server"""
    try:
        logger.info(f"Starting Web Server on {WEB_HOST}:{WEB_PORT}")
        flask_app.run(host=WEB_HOST, port=WEB_PORT, debug=False, use_reloader=False, threaded=True)
    except Exception as e:
        logger.error(f"Web server error: {e}")

def run_bot():
    """Run Telegram bot with polling"""
    if not bot:
        logger.error("Bot not initialized. Check your TOKEN.")
        return
    
    try:
        logger.info("Starting Telegram Bot polling...")
        # Remove webhook if any
        bot.remove_webhook()
        time.sleep(1)
        bot.infinity_polling(timeout=60, long_polling_timeout=30)
    except Exception as e:
        logger.error(f"Bot polling error: {e}")
        time.sleep(10)
        run_bot()  # Auto-restart

# ============================================================
# MAIN ENTRY POINT
# ============================================================
if __name__ == '__main__':
    print("""
    ╔══════════════════════════════════════════╗
    ║         LUXEMART PRO v1.0               ║
    ║   Premium E-Commerce Platform           ║
    ║   Telegram Bot + Web App                ║
    ╚══════════════════════════════════════════╝
    """)
    
    logger.info("=" * 50)
    logger.info("LUXEMART PRO System Starting...")
    logger.info(f"Database: {DATABASE_NAME}")
    logger.info(f"Web Server: {WEB_HOST}:{WEB_PORT}")
    logger.info(f"Developer: {DEV_USERNAME}")
    logger.info(f"Store: {db.get_setting('store_name', 'LUXEMART PRO')}")
    logger.info("=" * 50)
    
    # Start Web Server in separate thread
    web_thread = threading.Thread(target=run_web_server, daemon=True)
    web_thread.start()
    logger.info("Web server thread started")
    
    # Start Telegram Bot (main thread)
    try:
        run_bot()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        sys.exit(0)
