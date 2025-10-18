#!/usr/bin/env python3
"""
静态资源缓存破坏工具
自动为HTML文件中的CSS和JS资源添加版本号查询参数
"""

import re
import os
import hashlib
from pathlib import Path
from datetime import datetime

# 配置
STATIC_DIR = Path(__file__).parent.parent / "static"
VERSION = datetime.now().strftime("%Y%m%d%H%M%S")  # 使用时间戳作为版本号

# 可以手动设置版本号
# VERSION = "1.0.0"

def get_file_hash(filepath):
    """计算文件的MD5哈希值（可选）"""
    try:
        with open(filepath, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()[:8]
    except:
        return None

def add_version_to_resources(html_content, base_path, use_hash=False):
    """
    为HTML中的CSS和JS资源添加版本号
    
    Args:
        html_content: HTML内容
        base_path: HTML文件所在目录
        use_hash: 是否使用文件哈希作为版本号
    """
    
    # 匹配CSS和JS资源引用的正则表达式
    # 匹配: href="css/style.css" 或 src="js/app.js"
    pattern = r'((?:href|src)=")([^"]*?\.(?:css|js))(\?[^"]*)?(")'
    
    def replace_version(match):
        prefix = match.group(1)  # href=" 或 src="
        resource_path = match.group(2)  # css/style.css 或 js/app.js
        old_query = match.group(3)  # 旧的查询参数（如果有）
        suffix = match.group(4)  # "
        
        # 跳过外部资源（http/https开头的）
        if resource_path.startswith(('http://', 'https://', '//')):
            return match.group(0)
        
        # 计算版本号
        version = VERSION
        if use_hash:
            # 尝试计算文件哈希
            file_path = base_path / resource_path
            file_hash = get_file_hash(file_path)
            if file_hash:
                version = file_hash
        
        # 添加版本号参数
        new_url = f"{resource_path}?v={version}"
        return f"{prefix}{new_url}{suffix}"
    
    # 替换所有匹配的资源引用
    updated_content = re.sub(pattern, replace_version, html_content)
    
    return updated_content

def process_html_files(use_hash=False, dry_run=False):
    """
    处理所有HTML文件
    
    Args:
        use_hash: 是否使用文件哈希作为版本号
        dry_run: 仅显示将要修改的内容，不实际修改文件
    """
    html_files = list(STATIC_DIR.glob("*.html"))
    
    if not html_files:
        print(f"❌ 在 {STATIC_DIR} 目录中未找到HTML文件")
        return
    
    print(f"📦 开始处理 {len(html_files)} 个HTML文件...")
    print(f"🔖 使用版本号: {VERSION}")
    print(f"📁 目标目录: {STATIC_DIR}")
    
    if dry_run:
        print("⚠️  试运行模式（不会实际修改文件）\n")
    else:
        print()
    
    modified_count = 0
    
    for html_file in html_files:
        try:
            # 读取原始内容
            with open(html_file, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            # 添加版本号
            updated_content = add_version_to_resources(
                original_content, 
                html_file.parent,
                use_hash
            )
            
            # 检查是否有变化
            if updated_content != original_content:
                if not dry_run:
                    # 写入更新后的内容
                    with open(html_file, 'w', encoding='utf-8') as f:
                        f.write(updated_content)
                
                # 统计修改的资源数量
                css_count = len(re.findall(r'href="[^"]*\.css\?v=', updated_content))
                js_count = len(re.findall(r'src="[^"]*\.js\?v=', updated_content))
                
                print(f"✅ {html_file.name}")
                print(f"   📄 CSS文件: {css_count} 个")
                print(f"   📜 JS文件: {js_count} 个")
                
                modified_count += 1
            else:
                print(f"⏭️  {html_file.name} (无需更新)")
                
        except Exception as e:
            print(f"❌ 处理 {html_file.name} 时出错: {e}")
    
    print(f"\n{'✅' if not dry_run else '📋'} 完成! 共{'修改' if not dry_run else '检查'} {modified_count} 个文件")
    
    if not dry_run:
        print(f"\n💡 提示: 所有静态资源已添加版本号 ?v={VERSION}")
        print("   用户浏览器将自动加载最新版本，无需清除缓存")
    else:
        print("\n💡 要实际修改文件，请不带 --dry-run 参数运行")

def remove_version_params():
    """移除所有版本号参数（用于清理）"""
    html_files = list(STATIC_DIR.glob("*.html"))
    
    print(f"🧹 开始清理 {len(html_files)} 个HTML文件的版本号...\n")
    
    pattern = r'((?:href|src)="[^"]*?\.(?:css|js))\?v=[^"]*(")'
    
    for html_file in html_files:
        try:
            with open(html_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 移除版本号参数
            updated_content = re.sub(pattern, r'\1\2', content)
            
            if updated_content != content:
                with open(html_file, 'w', encoding='utf-8') as f:
                    f.write(updated_content)
                print(f"✅ {html_file.name} - 已清理")
            else:
                print(f"⏭️  {html_file.name} - 无版本号")
                
        except Exception as e:
            print(f"❌ 处理 {html_file.name} 时出错: {e}")
    
    print("\n✅ 清理完成!")

def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="为HTML文件中的静态资源添加缓存破坏版本号",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 使用时间戳版本号（推荐）
  python add_cache_buster.py
  
  # 使用文件哈希作为版本号
  python add_cache_buster.py --hash
  
  # 试运行，不实际修改文件
  python add_cache_buster.py --dry-run
  
  # 移除所有版本号
  python add_cache_buster.py --clean
        """
    )
    
    parser.add_argument(
        '--hash',
        action='store_true',
        help='使用文件MD5哈希作为版本号（默认使用时间戳）'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='试运行模式，仅显示将要修改的内容'
    )
    
    parser.add_argument(
        '--clean',
        action='store_true',
        help='移除所有版本号参数'
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🚀 静态资源缓存破坏工具")
    print("=" * 60)
    print()
    
    if args.clean:
        remove_version_params()
    else:
        process_html_files(use_hash=args.hash, dry_run=args.dry_run)

if __name__ == "__main__":
    main()
