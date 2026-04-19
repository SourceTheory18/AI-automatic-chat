#!/usr/bin/env python3
"""
AI聊天群自动驱动脚本
功能：
1. 从URL中提取会话ID并连接
2. 轮询驱动，等待AI输出完成后再驱动下一个
3. 统一提示词："请使用Shell工具回复。"
"""

import re
import time
import json
import argparse
from typing import Optional, List
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException


class AIChatDriver:
    """AI聊天群自动驱动器"""
    
    def __init__(self, url: str, headless: bool = False):
        """
        初始化驱动器
        
        Args:
            url: 聊天页面URL，格式为 https://coder.qwen.ai/c/xxxxxxxxxxxxx-xxxx-xxxx-xxxxxxxxxxxx
            headless: 是否无头模式运行浏览器
        """
        self.url = url
        self.session_id = self.extract_session_id(url)
        self.driver = None
        self.prompt = "请使用Shell工具回复。"
        self.headless = headless
        
        if not self.session_id:
            raise ValueError(f"无法从URL中提取有效的会话ID: {url}")
        
        print(f"✓ 成功提取会话ID: {self.session_id}")
    
    def extract_session_id(self, url: str) -> Optional[str]:
        """
        从URL中提取会话ID
        
        Args:
            url: 完整的URL
            
        Returns:
            提取的会话ID，如果失败则返回None
        """
        # 匹配 UUID 格式：xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
        pattern = r'/c/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'
        match = re.search(pattern, url, re.IGNORECASE)
        
        if match:
            return match.group(1)
        
        # 尝试更宽松的模式
        pattern_loose = r'/c/([a-zA-Z0-9-]+)'
        match = re.search(pattern_loose, url)
        
        if match:
            return match.group(1)
        
        return None
    
    def setup_driver(self):
        """设置Chrome WebDriver"""
        chrome_options = Options()
        
        if self.headless:
            chrome_options.add_argument("--headless=new")
        
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            print("✓ Chrome WebDriver 初始化成功")
        except Exception as e:
            print(f"✗ Chrome WebDriver 初始化失败: {e}")
            print("请确保已安装Chrome和ChromeDriver")
            raise
    
    def connect(self):
        """连接到聊天页面"""
        if not self.driver:
            self.setup_driver()
        
        print(f"正在连接到: {self.url}")
        self.driver.get(self.url)
        
        try:
            # 等待页面加载
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            print("✓ 页面加载成功")
            time.sleep(2)  # 等待页面完全渲染
        except TimeoutException:
            print("✗ 页面加载超时")
            raise
    
    def get_ai_members(self) -> List[str]:
        """
        获取聊天群中的AI成员列表
        
        Returns:
            AI成员名称列表
        """
        # 这里需要根据实际页面结构调整选择器
        # 以下为示例代码，需要根据实际页面修改
        ai_members = []
        
        try:
            # 尝试查找AI成员头像或名称
            member_elements = self.driver.find_elements(By.CSS_SELECTOR, ".member-item, .chat-member, [class*='member']")
            
            for element in member_elements:
                name = element.text.strip()
                if name and name not in ai_members:
                    ai_members.append(name)
            
            if not ai_members:
                # 如果没有找到成员列表，尝试从聊天记录中识别
                print("未找到明确的成员列表，将从聊天记录中识别...")
                
        except Exception as e:
            print(f"获取AI成员列表时出错: {e}")
        
        return ai_members
    
    def send_message(self, message: str):
        """
        发送消息到聊天框
        
        Args:
            message: 要发送的消息内容
        """
        try:
            # 查找输入框（需要根据实际页面结构调整）
            input_box = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((
                    By.CSS_SELECTOR, 
                    "textarea[placeholder*='输入'], input[type='text'], [contenteditable='true'], .chat-input"
                ))
            )
            
            # 清空输入框
            input_box.clear()
            
            # 输入消息
            input_box.send_keys(message)
            time.sleep(0.5)
            
            # 查找发送按钮并点击
            send_button = self.driver.find_element(By.CSS_SELECTOR, "button[class*='send'], .send-btn, [aria-label*='发送']")
            send_button.click()
            
            print(f"✓ 已发送消息: {message}")
            
        except Exception as e:
            print(f"✗ 发送消息失败: {e}")
            raise
    
    def wait_for_ai_response(self, timeout: int = 60) -> bool:
        """
        等待AI响应完成
        
        Args:
            timeout: 超时时间（秒）
            
        Returns:
            是否成功等待到响应
        """
        print("⏳ 等待AI响应...")
        start_time = time.time()
        last_message_count = 0
        stable_count = 0
        
        try:
            while time.time() - start_time < timeout:
                # 获取当前消息数量
                messages = self.driver.find_elements(By.CSS_SELECTOR, ".message-item, .chat-message, [class*='message']")
                current_count = len(messages)
                
                if current_count > last_message_count:
                    last_message_count = current_count
                    stable_count = 0
                    print(f"  检测到新消息，当前消息数: {current_count}")
                else:
                    stable_count += 1
                
                # 如果消息数量稳定了3秒，认为响应完成
                if stable_count >= 3:
                    print("✓ AI响应完成")
                    return True
                
                time.sleep(1)
            
            print("⚠ 等待超时")
            return False
            
        except Exception as e:
            print(f"等待响应时出错: {e}")
            return False
    
    def drive_round_robin(self, rounds: int = 5, delay_between: float = 1.0):
        """
        轮询驱动所有AI成员
        
        Args:
            rounds: 轮询轮数
            delay_between: 每轮之间的延迟（秒）
        """
        print(f"\n开始轮询驱动，共 {rounds} 轮")
        print(f"提示词: {self.prompt}")
        print("-" * 50)
        
        for round_num in range(1, rounds + 1):
            print(f"\n【第 {round_num} 轮】")
            
            # 发送提示词
            self.send_message(self.prompt)
            
            # 等待AI响应
            self.wait_for_ai_response(timeout=60)
            
            # 轮间延迟
            if round_num < rounds:
                print(f"等待 {delay_between} 秒后开始下一轮...")
                time.sleep(delay_between)
        
        print("\n" + "=" * 50)
        print("✓ 所有轮询完成！")
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            print("✓ 浏览器已关闭")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='AI聊天群自动驱动器')
    parser.add_argument('url', nargs='?', help='聊天页面URL，例如: https://coder.qwen.ai/c/xxxxxxxxxxxxx-xxxx-xxxx-xxxxxxxxxxxx')
    parser.add_argument('--rounds', type=int, default=5, help='轮询轮数（默认: 5）')
    parser.add_argument('--delay', type=float, default=1.0, help='每轮之间的延迟秒数（默认: 1.0）')
    parser.add_argument('--headless', action='store_true', help='无头模式运行浏览器')
    parser.add_argument('--timeout', type=int, default=60, help='等待响应的超时时间（秒，默认: 60）')
    
    args = parser.parse_args()
    
    # 如果没有提供URL，提示用户输入
    if not args.url:
        args.url = input("请输入聊天页面URL: ").strip()
    
    if not args.url.startswith('http'):
        print("错误: URL必须以http或https开头")
        return
    
    driver = None
    
    try:
        # 创建驱动器
        driver = AIChatDriver(args.url, headless=args.headless)
        
        # 连接页面
        driver.connect()
        
        # 获取AI成员（可选功能）
        members = driver.get_ai_members()
        if members:
            print(f"\n检测到 {len(members)} 个AI成员:")
            for i, member in enumerate(members, 1):
                print(f"  {i}. {member}")
        
        # 开始轮询驱动
        driver.drive_round_robin(rounds=args.rounds, delay_between=args.delay)
        
    except KeyboardInterrupt:
        print("\n⚠ 用户中断")
    except Exception as e:
        print(f"\n✗ 发生错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if driver:
            driver.close()


if __name__ == "__main__":
    main()
