#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Windows 网络设置管理器
快速保存和切换多组网络配置（IP、子网掩码、网关、DNS）
需要管理员权限运行
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import subprocess
import json
import os
import re
import ctypes
import sys
from datetime import datetime


class NetworkSettingsManager:
    def __init__(self, root):
        self.root = root
        self.root.title("Windows 网络设置管理器")
        
        # 获取DPI缩放比例并计算字体大小
        self.dpi_scale = self.get_dpi_scale()
        self.base_font_size = 9
        self.scaled_font_size = int(self.base_font_size * self.dpi_scale)
        self.title_font_size = int(16 * self.dpi_scale)
        
        # 根据DPI调整窗口大小
        base_width = 1000
        base_height = 750
        scaled_width = int(base_width * self.dpi_scale)
        scaled_height = int(base_height * self.dpi_scale)
        self.root.geometry(f"{scaled_width}x{scaled_height}")
        
        # 高DPI支持
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except:
            pass
        
        # 获取配置文件路径（支持py文件和打包后的exe）
        self.config_file = os.path.join(self.get_executable_dir(), "network_configs.json")
        self.configurations = []
        self.network_adapters = []  # 缓存网络适配器列表
        
        # 不再启动时显示管理员权限警告，改为在需要时动态请求
        # 加载网络适配器
        self.network_adapters = self.get_network_adapters()
        
        self.create_gui()
        self.load_configurations()
        self.refresh_config_list()
        self.refresh_adapter_list()
    
    def get_executable_dir(self):
        """获取程序所在目录（支持py文件和打包后的exe）"""
        if getattr(sys, 'frozen', False):
            # 如果是打包后的exe文件
            # sys.executable 指向 exe 文件路径
            return os.path.dirname(sys.executable)
        else:
            # 如果是py文件
            return os.path.dirname(os.path.abspath(__file__))
        
    def get_dpi_scale(self):
        """获取Windows DPI缩放比例"""
        try:
            # 获取系统DPI
            user32 = ctypes.windll.user32
            user32.SetProcessDPIAware()
            dpi = user32.GetDpiForSystem()
            # 96 DPI = 100% 缩放
            scale = dpi / 96.0
            return scale
        except:
            return 1.0  # 默认无缩放
    
    def is_admin(self):
        """检查是否具有管理员权限"""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except:
            return False
    
    def run_as_admin(self):
        """以管理员权限重新运行程序"""
        try:
            if sys.argv[0].endswith('.py'):
                # 如果是Python脚本
                ctypes.windll.shell32.ShellExecuteW(
                    None, 
                    "runas", 
                    sys.executable,  # python.exe
                    f'"{sys.argv[0]}"',  # 脚本路径
                    None, 
                    1
                )
            else:
                # 如果是exe文件
                ctypes.windll.shell32.ShellExecuteW(
                    None, 
                    "runas", 
                    sys.executable,  # exe路径
                    None, 
                    None, 
                    1
                )
            # 关闭当前程序
            self.root.destroy()
            sys.exit(0)
        except Exception as e:
            messagebox.showerror("错误", f"无法以管理员权限启动程序：{str(e)}")
            return False
        return True
    
    def create_gui(self):
        """创建GUI界面"""
        # 使用ttk样式
        style = ttk.Style()
        style.theme_use('clam')
        
        # 配置ttk样式字体大小
        default_font = ('Microsoft YaHei UI', self.scaled_font_size)
        style.configure('.', font=default_font)
        style.configure('TButton', font=default_font)
        style.configure('TLabel', font=default_font)
        style.configure('TLabelframe.Label', font=default_font)
        
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置权重使界面可调整大小
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=3)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(
            main_frame, 
            text="网络设置管理器", 
            font=('Microsoft YaHei UI', self.title_font_size, 'bold')
        )
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10), sticky=tk.W)
        
        # 左侧：配置列表框架
        list_frame = ttk.LabelFrame(main_frame, text="已保存的网络配置", padding="10")
        list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10), padx=(0, 5))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 配置列表（使用Treeview显示更多信息）
        columns = ('name', 'adapter', 'type', 'ip', 'gateway', 'dns')
        self.config_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=12)
        
        # 设置列标题
        self.config_tree.heading('name', text='配置名称')
        self.config_tree.heading('adapter', text='适配器')
        self.config_tree.heading('type', text='类型')
        self.config_tree.heading('ip', text='IP地址')
        self.config_tree.heading('gateway', text='网关')
        self.config_tree.heading('dns', text='DNS')
        
        # 设置列宽（根据DPI缩放）
        self.config_tree.column('name', width=int(150 * self.dpi_scale))
        self.config_tree.column('adapter', width=int(120 * self.dpi_scale))
        self.config_tree.column('type', width=int(80 * self.dpi_scale))
        self.config_tree.column('ip', width=int(120 * self.dpi_scale))
        self.config_tree.column('gateway', width=int(120 * self.dpi_scale))
        self.config_tree.column('dns', width=int(120 * self.dpi_scale))
        
        # 配置Treeview字体
        tree_font = ('Microsoft YaHei UI', self.scaled_font_size)
        style.configure('Treeview', font=tree_font, rowheight=int(25 * self.dpi_scale))
        style.configure('Treeview.Heading', font=tree_font)
        
        # 滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.config_tree.yview)
        self.config_tree.configure(yscrollcommand=scrollbar.set)
        
        self.config_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # 右侧：网络适配器列表框架
        adapter_frame = ttk.LabelFrame(main_frame, text="可用网络适配器", padding="10")
        adapter_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10), padx=(5, 0))
        adapter_frame.columnconfigure(0, weight=1)
        adapter_frame.rowconfigure(0, weight=1)
        
        # 适配器列表
        adapter_listbox_frame = ttk.Frame(adapter_frame)
        adapter_listbox_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        adapter_listbox_frame.columnconfigure(0, weight=1)
        adapter_listbox_frame.rowconfigure(0, weight=1)
        
        adapter_scrollbar = ttk.Scrollbar(adapter_listbox_frame, orient=tk.VERTICAL)
        adapter_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        self.adapter_listbox = tk.Listbox(
            adapter_listbox_frame,
            yscrollcommand=adapter_scrollbar.set,
            font=('Microsoft YaHei UI', self.scaled_font_size),
            activestyle='none'
        )
        self.adapter_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        adapter_scrollbar.config(command=self.adapter_listbox.yview)
        
        # 适配器操作按钮
        adapter_btn_frame = ttk.Frame(adapter_frame)
        adapter_btn_frame.grid(row=1, column=0, pady=(10, 0), sticky=(tk.W, tk.E))
        
        ttk.Button(
            adapter_btn_frame,
            text="🔄 刷新适配器",
            command=self.refresh_adapter_list
        ).pack(fill=tk.X, pady=2)
        
        ttk.Button(
            adapter_btn_frame,
            text="📥 备份选中适配器",
            command=self.backup_selected_adapter
        ).pack(fill=tk.X, pady=2)
        
        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E))
        
        # 配置管理按钮
        config_frame = ttk.LabelFrame(button_frame, text="配置管理", padding="5")
        config_frame.grid(row=0, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(
            config_frame,
            text="➕ 新建配置",
            command=self.new_config
        ).grid(row=0, column=0, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        ttk.Button(
            config_frame,
            text="✏️ 编辑配置",
            command=self.edit_config
        ).grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        ttk.Button(
            config_frame,
            text="🗑️ 删除配置",
            command=self.delete_config
        ).grid(row=0, column=2, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        config_frame.columnconfigure(0, weight=1)
        config_frame.columnconfigure(1, weight=1)
        config_frame.columnconfigure(2, weight=1)
        
        # 应用配置按钮
        apply_frame = ttk.LabelFrame(button_frame, text="应用配置", padding="5")
        apply_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E))
        
        self.apply_btn = ttk.Button(
            apply_frame,
            text="✅ 应用选中的配置",
            command=self.apply_config
        )
        self.apply_btn.grid(row=0, column=0, padx=5, pady=5, sticky=(tk.W, tk.E))
        
        apply_warning = ttk.Label(
            apply_frame,
            text="⚠️ 应用配置需要管理员权限，可能导致网络短暂中断",
            foreground='orange'
        )
        apply_warning.grid(row=0, column=1, padx=10)
        
        apply_frame.columnconfigure(0, weight=0)
        apply_frame.columnconfigure(1, weight=1)
        
        # 状态栏
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ttk.Label(
            main_frame,
            textvariable=self.status_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            font=('Microsoft YaHei UI', self.scaled_font_size)
        )
        status_bar.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(10, 0))
    
    def get_network_adapters(self):
        """获取所有网络适配器列表"""
        try:
            # 使用bytes输出，然后尝试不同编码
            result = subprocess.run(
                ['netsh', 'interface', 'show', 'interface'],
                capture_output=True
            )
            
            # 先尝试UTF-8，如果失败再尝试GBK
            output = None
            for encoding in ['utf-8', 'gbk', 'gb2312']:
                try:
                    output = result.stdout.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if output is None:
                # 最后倒退方案：使用replace
                output = result.stdout.decode('utf-8', errors='replace')
            
            adapters = []
            lines = output.split('\n')
            
            # 跳过标题行和分隔线
            for i, line in enumerate(lines):
                line = line.strip()
                
                # 跳过空行、标题行和分隔线（支持中英文）
                if not line or '---' in line:
                    continue
                if '管理员状态' in line or 'Admin State' in line:
                    continue
                if '状态' in line and '类型' in line:  # 中文标题
                    continue
                if 'State' in line and 'Type' in line and 'Interface' in line:  # 英文标题
                    continue
                
                # 解析输出
                # 中文格式: 管理员状态    状态           类型             接口名称
                # 英文格式: Admin State    State          Type             Interface Name
                # 示例: Enabled        Connected      Dedicated        以太网
                parts = line.split()
                
                # 至少需要4个部分（管理员状态、状态、类型、接口名称）
                if len(parts) >= 4:
                    # 前3列是固定的，第4列开始是接口名称（可能包含空格）
                    adapter_name = ' '.join(parts[3:])
                    if adapter_name and adapter_name not in adapters:
                        adapters.append(adapter_name)
            
            return adapters
        except Exception as e:
            messagebox.showerror("错误", f"获取网络适配器失败：{str(e)}")
            return []
    
    def get_current_settings(self, adapter_name):
        """读取指定适配器的当前网络配置"""
        try:
            # 使用bytes输出，然后尝试不同编码
            result = subprocess.run(
                ['netsh', 'interface', 'ip', 'show', 'config', adapter_name],
                capture_output=True
            )
            
            # 先尝试UTF-8，如果失败再尝试GBK
            output = None
            for encoding in ['utf-8', 'gbk', 'gb2312']:
                try:
                    output = result.stdout.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if output is None:
                # 最后倒退方案
                output = result.stdout.decode('utf-8', errors='replace')
            
            config = {
                'adapter': adapter_name,
                'use_dhcp': True,
                'ip_address': '',
                'subnet_mask': '',
                'gateway': '',
                'dns_primary': '',
                'dns_secondary': ''
            }
            
            # 检查是否使用DHCP（支持中英文）
            # 中文格式: "DHCP 已启用:                          否"
            # 英文格式: "DHCP enabled:                         No"
            dhcp_match = re.search(r'DHCP\s+(?:已启用|enabled)[:\s]+([^\r\n]+)', output, re.IGNORECASE)
            if dhcp_match:
                dhcp_status = dhcp_match.group(1).strip()
                config['use_dhcp'] = ('是' in dhcp_status or 'Yes' in dhcp_status or 'yes' in dhcp_status)
            
            # 提取IP地址（支持中英文）
            # 中文: "IP 地址:                           192.168.0.3"
            # 英文: "IP Address:                           192.168.0.3"
            ip_match = re.search(r'IP\s+(?:地址|Address)[:\s]+([\d.]+)', output, re.IGNORECASE)
            if ip_match:
                config['ip_address'] = ip_match.group(1)
            
            # 提取子网掩码（支持中英文）
            # 中文: "子网前缀:                        192.168.0.0/24 (掩码 255.255.255.0)"
            # 英文: "Subnet Prefix:                        192.168.0.0/24 (mask 255.255.255.0)"
            mask_match = re.search(r'(?:子网前缀|Subnet\s+Prefix)[:\s]+.*?(?:掩码|mask)\s+([\d.]+)', output, re.IGNORECASE)
            if mask_match:
                config['subnet_mask'] = mask_match.group(1)
            
            # 提取网关（支持中英文）
            # 中文: "默认网关:                         192.168.0.35"
            # 英文: "Default Gateway:                      192.168.0.35"
            gateway_match = re.search(r'(?:默认网关|Default\s+Gateway)[:\s]+([\d.]+)', output, re.IGNORECASE)
            if gateway_match:
                config['gateway'] = gateway_match.group(1)
            
            # 提取DNS服务器（支持中英文）
            # 中文: "静态配置的 DNS 服务器:            192.168.0.37"
            # 英文: "Statically Configured DNS Servers:    192.168.0.37"
            dns_pattern = r'(?:静态配置的\s+DNS\s+服务器|Statically\s+Configured\s+DNS\s+Servers|DNS\s+(?:服务器|Servers))[:\s]+([\d.]+)'
            dns_matches = re.findall(dns_pattern, output, re.IGNORECASE)
            
            # 还要查找后续行的DNS（只有空格和IP的行）
            if dns_matches:
                # 找到第一个DNS后，继续查找后续行的DNS
                lines = output.split('\n')
                in_dns_section = False
                for line in lines:
                    if re.search(r'DNS\s+(?:服务器|Servers)', line, re.IGNORECASE):
                        in_dns_section = True
                        continue
                    if in_dns_section:
                        # 检查是否是只包含空格和IP地址的行
                        ip_only = re.search(r'^\s+([\d.]+)\s*$', line)
                        if ip_only:
                            if ip_only.group(1) not in dns_matches:
                                dns_matches.append(ip_only.group(1))
                        elif line.strip() and not line.strip()[0].isdigit() and not line.strip().startswith(' '):
                            # 遇到新的字段，停止
                            break
            
            if dns_matches:
                config['dns_primary'] = dns_matches[0] if len(dns_matches) > 0 else ''
                config['dns_secondary'] = dns_matches[1] if len(dns_matches) > 1 else ''
            
            return config
            
        except Exception as e:
            messagebox.showerror("错误", f"读取网络配置失败：{str(e)}")
            return None
    
    def apply_network_settings(self, config):
        """应用网络配置到Windows"""
        if not self.is_admin():
            messagebox.showerror(
                "权限不足",
                "应用网络配置需要管理员权限。\n请以管理员身份重新运行程序。"
            )
            return False
        
        try:
            adapter_name = config['adapter']
            
            if config['use_dhcp']:
                # 设置为DHCP模式
                subprocess.run(
                    ['netsh', 'interface', 'ip', 'set', 'address', 
                     adapter_name, 'dhcp'],
                    check=True
                )
                subprocess.run(
                    ['netsh', 'interface', 'ip', 'set', 'dns',
                     adapter_name, 'dhcp'],
                    check=True
                )
            else:
                # 设置静态IP
                cmd = ['netsh', 'interface', 'ip', 'set', 'address',
                       adapter_name, 'static',
                       config['ip_address'],
                       config['subnet_mask']]
                
                if config['gateway']:
                    cmd.append(config['gateway'])
                else:
                    cmd.append('none')
                
                subprocess.run(cmd, check=True)
                
                # 设置DNS
                if config['dns_primary']:
                    subprocess.run(
                        ['netsh', 'interface', 'ip', 'set', 'dns',
                         adapter_name, 'static', config['dns_primary']],
                        check=True
                    )
                
                if config['dns_secondary']:
                    subprocess.run(
                        ['netsh', 'interface', 'ip', 'add', 'dns',
                         adapter_name, config['dns_secondary'], 'index=2'],
                        check=True
                    )
            
            return True
            
        except subprocess.CalledProcessError as e:
            messagebox.showerror("错误", f"应用网络配置失败：{str(e)}")
            return False
        except Exception as e:
            messagebox.showerror("错误", f"应用网络配置时发生错误：{str(e)}")
            return False
    
    def load_configurations(self):
        """从JSON文件加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.configurations = json.load(f)
            except Exception as e:
                messagebox.showerror("错误", f"加载配置文件失败：{str(e)}")
                self.configurations = []
        else:
            self.configurations = []
    
    def save_configurations(self):
        """保存配置到JSON文件"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.configurations, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            messagebox.showerror("错误", f"保存配置文件失败：{str(e)}")
            return False
    
    def refresh_config_list(self):
        """刷新配置列表显示"""
        # 清空现有项
        for item in self.config_tree.get_children():
            self.config_tree.delete(item)
        
        # 添加配置
        for config in self.configurations:
            config_type = "DHCP" if config.get('use_dhcp', False) else "静态IP"
            ip_addr = config.get('ip_address', 'N/A') if not config.get('use_dhcp', False) else '自动获取'
            gateway = config.get('gateway', 'N/A')
            dns = config.get('dns_primary', 'N/A')
            
            self.config_tree.insert('', tk.END, values=(
                config.get('config_name', '未命名'),
                config.get('adapter', 'N/A'),
                config_type,
                ip_addr,
                gateway,
                dns
            ))
    
    def refresh_adapter_list(self):
        """刷新网络适配器列表"""
        self.network_adapters = self.get_network_adapters()
        self.adapter_listbox.delete(0, tk.END)
        
        for adapter in self.network_adapters:
            self.adapter_listbox.insert(tk.END, adapter)
        
        self.status_var.set(f"已找到 {len(self.network_adapters)} 个网络适配器")
    
    def backup_selected_adapter(self):
        """备份选中的网络适配器配置"""
        selection = self.adapter_listbox.curselection()
        
        if not selection:
            messagebox.showwarning("提示", "请先在右侧选择要备份的网络适配器")
            return
        
        selected_adapter = self.network_adapters[selection[0]]
        self.backup_adapter(selected_adapter)
    
    def backup_adapter(self, adapter_name):
        """备份指定适配器的配置"""
        self.status_var.set(f"正在读取 {adapter_name} 的配置...")
        self.root.update()
        
        # 读取当前配置
        current_config = self.get_current_settings(adapter_name)
        
        if not current_config:
            self.status_var.set("读取配置失败")
            return
        
        # 生成默认配置名称（带时间戳）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"备份-{adapter_name}-{timestamp}"
        
        # 弹出保存对话框
        dialog = ConfigEditDialog(self.root, current_config, default_name, self.network_adapters, self.dpi_scale)
        
        if dialog.result:
            # 添加到配置列表
            self.configurations.append(dialog.result)
            self.save_configurations()
            self.refresh_config_list()
            self.status_var.set(f"配置 '{dialog.result['config_name']}' 已保存")
            messagebox.showinfo("成功", f"已保存配置：{dialog.result['config_name']}")
    
    def quick_backup_current(self):
        """快速备份当前网络配置（保留原有功能）"""
        # 获取网络适配器列表
        adapters = self.network_adapters if self.network_adapters else self.get_network_adapters()
        
        if not adapters:
            messagebox.showerror("错误", "未找到可用的网络适配器")
            return
        
        # 如果只有一个适配器，直接使用；否则让用户选择
        if len(adapters) == 1:
            selected_adapter = adapters[0]
        else:
            # 创建选择对话框
            dialog = AdapterSelectionDialog(self.root, adapters, self.dpi_scale)
            selected_adapter = dialog.result
            
            if not selected_adapter:
                return  # 用户取消
        
        self.backup_adapter(selected_adapter)
    
    def new_config(self):
        """新建配置"""
        adapters = self.network_adapters if self.network_adapters else self.get_network_adapters()
        
        if not adapters:
            messagebox.showerror("错误", "未找到可用的网络适配器")
            return
        
        # 创建空配置
        empty_config = {
            'adapter': adapters[0],
            'use_dhcp': False,
            'ip_address': '',
            'subnet_mask': '255.255.255.0',
            'gateway': '',
            'dns_primary': '',
            'dns_secondary': ''
        }
        
        dialog = ConfigEditDialog(self.root, empty_config, "新配置", adapters, self.dpi_scale)
        
        if dialog.result:
            self.configurations.append(dialog.result)
            self.save_configurations()
            self.refresh_config_list()
            self.status_var.set(f"配置 '{dialog.result['config_name']}' 已创建")
    
    def edit_config(self):
        """编辑选中的配置"""
        selection = self.config_tree.selection()
        if not selection:
            messagebox.showwarning("提示", "请先选择要编辑的配置")
            return
        
        # 获取选中项的索引
        index = self.config_tree.index(selection[0])
        config = self.configurations[index]
        
        adapters = self.network_adapters if self.network_adapters else self.get_network_adapters()
        
        dialog = ConfigEditDialog(
            self.root,
            config.copy(),
            config['config_name'],
            adapters,
            self.dpi_scale
        )
        
        if dialog.result:
            self.configurations[index] = dialog.result
            self.save_configurations()
            self.refresh_config_list()
            self.status_var.set(f"配置 '{dialog.result['config_name']}' 已更新")
    
    def delete_config(self):
        """删除选中的配置"""
        selection = self.config_tree.selection()
        if not selection:
            messagebox.showwarning("提示", "请先选择要删除的配置")
            return
        
        # 获取选中项的索引
        index = self.config_tree.index(selection[0])
        config_name = self.configurations[index]['config_name']
        
        if messagebox.askyesno("确认删除", f"确定要删除配置 '{config_name}' 吗？"):
            del self.configurations[index]
            self.save_configurations()
            self.refresh_config_list()
            self.status_var.set(f"配置 '{config_name}' 已删除")
    
    def apply_config(self):
        """应用选中的配置"""
        selection = self.config_tree.selection()
        if not selection:
            messagebox.showwarning("提示", "请先选择要应用的配置")
            return
        
        # 检查管理员权限
        if not self.is_admin():
            result = messagebox.askyesno(
                "需要管理员权限",
                "应用网络配置需要管理员权限。\n\n"
                "是否要以管理员身份重新启动程序？\n\n"
                "点击'是'将关闭当前窗口并以管理员身份重启。\n"
                "点击'否'将取消操作。",
                icon='warning'
            )
            if result:
                self.run_as_admin()
            return
        
        # 获取选中项的索引
        index = self.config_tree.index(selection[0])
        config = self.configurations[index]
        
        # 确认对话框
        config_info = f"配置名称: {config['config_name']}\n"
        config_info += f"网络适配器: {config['adapter']}\n"
        if config['use_dhcp']:
            config_info += "IP设置: DHCP 自动获取"
        else:
            config_info += f"IP地址: {config['ip_address']}\n"
            config_info += f"子网掩码: {config['subnet_mask']}\n"
            config_info += f"网关: {config['gateway']}\n"
            config_info += f"DNS: {config['dns_primary']}"
        
        if not messagebox.askyesno(
            "确认应用配置",
            f"确定要应用以下配置吗？\n\n{config_info}\n\n⚠️ 这可能会导致网络短暂中断。"
        ):
            return
        
        self.status_var.set(f"正在应用配置...")
        self.root.update()
        
        if self.apply_network_settings(config):
            self.status_var.set(f"配置 '{config['config_name']}' 已应用成功")
            messagebox.showinfo("成功", "网络配置已应用！")
        else:
            self.status_var.set("应用配置失败")


class AdapterSelectionDialog:
    """网络适配器选择对话框"""
    def __init__(self, parent, adapters, dpi_scale=1.0):
        self.result = None
        
        dialog = tk.Toplevel(parent)
        dialog.title("选择网络适配器")
        
        # 根据DPI缩放窗口大小
        width = int(400 * dpi_scale)
        height = int(300 * dpi_scale)
        dialog.geometry(f"{width}x{height}")
        dialog.transient(parent)
        dialog.grab_set()
        
        font_size = int(10 * dpi_scale)
        
        # 标签
        label = ttk.Label(
            dialog,
            text="请选择要读取配置的网络适配器：",
            font=('Microsoft YaHei UI', font_size)
        )
        label.pack(pady=10)
        
        # 列表框
        frame = ttk.Frame(dialog)
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        listbox = tk.Listbox(frame, yscrollcommand=scrollbar.set, font=('Microsoft YaHei UI', font_size))
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=listbox.yview)
        
        for adapter in adapters:
            listbox.insert(tk.END, adapter)
        
        listbox.selection_set(0)  # 默认选中第一项
        
        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        def on_ok():
            selection = listbox.curselection()
            if selection:
                self.result = adapters[selection[0]]
                dialog.destroy()
        
        def on_cancel():
            dialog.destroy()
        
        ttk.Button(button_frame, text="确定", command=on_ok, width=10).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=on_cancel, width=10).pack(side=tk.LEFT, padx=5)
        
        # 双击列表项也可以确定
        listbox.bind('<Double-Button-1>', lambda e: on_ok())
        
        # 居中显示
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        parent.wait_window(dialog)


class ConfigEditDialog:
    """配置编辑对话框"""
    def __init__(self, parent, config, default_name, adapters, dpi_scale=1.0):
        self.result = None
        
        dialog = tk.Toplevel(parent)
        dialog.title("编辑网络配置")
        
        # 根据DPI缩放窗口大小
        width = int(550 * dpi_scale)
        height = int(600 * dpi_scale)
        dialog.geometry(f"{width}x{height}")
        dialog.transient(parent)
        dialog.grab_set()
        
        font_size = int(9 * dpi_scale)
        label_font = ('Microsoft YaHei UI', font_size)
        hint_font = ('Microsoft YaHei UI', int(8 * dpi_scale))
        
        # 主框架
        main_frame = ttk.Frame(dialog, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        row = 0
        
        # 配置名称
        ttk.Label(main_frame, text="配置名称:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        name_var = tk.StringVar(value=default_name)
        ttk.Entry(main_frame, textvariable=name_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        # 网络适配器
        ttk.Label(main_frame, text="网络适配器:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        adapter_var = tk.StringVar(value=config.get('adapter', adapters[0] if adapters else ''))
        adapter_combo = ttk.Combobox(main_frame, textvariable=adapter_var, values=adapters, width=37, font=label_font)
        adapter_combo.grid(row=row, column=1, pady=5)
        row += 1
        
        # 分隔线
        ttk.Separator(main_frame, orient=tk.HORIZONTAL).grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        row += 1
        
        # DHCP或静态IP
        use_dhcp_var = tk.BooleanVar(value=config.get('use_dhcp', False))
        
        ttk.Label(main_frame, text="IP配置模式:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        mode_frame = ttk.Frame(main_frame)
        mode_frame.grid(row=row, column=1, sticky=tk.W, pady=5)
        
        ttk.Radiobutton(mode_frame, text="DHCP (自动获取)", variable=use_dhcp_var, value=True).pack(side=tk.LEFT)
        ttk.Radiobutton(mode_frame, text="静态IP", variable=use_dhcp_var, value=False).pack(side=tk.LEFT, padx=10)
        row += 1
        
        # 静态IP配置
        ttk.Label(main_frame, text="IP地址:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        ip_var = tk.StringVar(value=config.get('ip_address', ''))
        ttk.Entry(main_frame, textvariable=ip_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        ttk.Label(main_frame, text="子网掩码:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        mask_var = tk.StringVar(value=config.get('subnet_mask', '255.255.255.0'))
        ttk.Entry(main_frame, textvariable=mask_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        ttk.Label(main_frame, text="默认网关:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        gateway_var = tk.StringVar(value=config.get('gateway', ''))
        ttk.Entry(main_frame, textvariable=gateway_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        # 分隔线
        ttk.Separator(main_frame, orient=tk.HORIZONTAL).grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        row += 1
        
        # DNS配置
        ttk.Label(main_frame, text="首选DNS:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        dns1_var = tk.StringVar(value=config.get('dns_primary', ''))
        ttk.Entry(main_frame, textvariable=dns1_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        ttk.Label(main_frame, text="备用DNS:", font=label_font).grid(row=row, column=0, sticky=tk.W, pady=5)
        dns2_var = tk.StringVar(value=config.get('dns_secondary', ''))
        ttk.Entry(main_frame, textvariable=dns2_var, width=40, font=label_font).grid(row=row, column=1, pady=5)
        row += 1
        
        # 常用DNS提示
        dns_hint = ttk.Label(
            main_frame,
            text="提示: 常用DNS - 阿里: 223.5.5.5 / 223.6.6.6  |  腾讯: 119.29.29.29  |  Google: 8.8.8.8",
            foreground='gray',
            font=hint_font
        )
        dns_hint.grid(row=row, column=0, columnspan=2, pady=10)
        row += 1
        
        # 按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=row, column=0, columnspan=2, pady=20)
        
        def on_save():
            config_name = name_var.get().strip()
            if not config_name:
                messagebox.showwarning("警告", "请输入配置名称")
                return
            
            if not use_dhcp_var.get():
                # 验证IP地址格式
                if not self.validate_ip(ip_var.get()):
                    messagebox.showwarning("警告", "IP地址格式不正确")
                    return
                
                if not self.validate_ip(mask_var.get()):
                    messagebox.showwarning("警告", "子网掩码格式不正确")
                    return
            
            self.result = {
                'config_name': config_name,
                'adapter': adapter_var.get(),
                'use_dhcp': use_dhcp_var.get(),
                'ip_address': ip_var.get().strip(),
                'subnet_mask': mask_var.get().strip(),
                'gateway': gateway_var.get().strip(),
                'dns_primary': dns1_var.get().strip(),
                'dns_secondary': dns2_var.get().strip()
            }
            dialog.destroy()
        
        def on_cancel():
            dialog.destroy()
        
        ttk.Button(button_frame, text="保存", command=on_save, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=on_cancel, width=15).pack(side=tk.LEFT, padx=5)
        
        # 居中显示
        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")
        
        parent.wait_window(dialog)
    
    def validate_ip(self, ip):
        """验证IP地址格式"""
        if not ip:
            return True  # 允许为空
        pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
        if not re.match(pattern, ip):
            return False
        parts = ip.split('.')
        return all(0 <= int(part) <= 255 for part in parts)


def main():
    root = tk.Tk()
    app = NetworkSettingsManager(root)
    root.mainloop()


if __name__ == "__main__":
    main()
