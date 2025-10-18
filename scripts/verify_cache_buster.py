#!/usr/bin/env python3
"""
验证缓存破坏工具
检查所有HTML文件是否正确添加了版本号
"""

import re
from pathlib import Path
from collections import defaultdict

STATIC_DIR = Path(__file__).parent.parent / "static"

def verify_cache_busters():
    """验证所有HTML文件的缓存破坏配置"""
    
    html_files = list(STATIC_DIR.glob("*.html"))
    
    if not html_files:
        print("❌ 未找到HTML文件")
        return False
    
    print("=" * 60)
    print("🔍 验证缓存破坏配置")
    print("=" * 60)
    print()
    
    all_valid = True
    stats = defaultdict(int)
    
    # 正则表达式
    versioned_pattern = r'(?:href|src)="([^"]*?\.(?:css|js))\?v=([^"]*)"'
    unversioned_pattern = r'(?:href|src)="([^"]*?\.(?:css|js))"(?!\?v=)'
    
    for html_file in html_files:
        try:
            with open(html_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 查找带版本号的资源
            versioned = re.findall(versioned_pattern, content)
            
            # 查找不带版本号的本地资源（排除外部CDN）
            all_resources = re.findall(unversioned_pattern, content)
            unversioned = [
                r for r in all_resources 
                if not r.startswith(('http://', 'https://', '//'))
            ]
            
            stats['total_files'] += 1
            stats['versioned_resources'] += len(versioned)
            stats['unversioned_resources'] += len(unversioned)
            
            # 检查是否有不带版本号的本地资源
            if unversioned:
                all_valid = False
                print(f"⚠️  {html_file.name}")
                print(f"   ✅ 已添加版本号: {len(versioned)} 个")
                print(f"   ❌ 缺少版本号: {len(unversioned)} 个")
                for resource in unversioned:
                    print(f"      - {resource}")
                print()
            else:
                print(f"✅ {html_file.name}")
                if versioned:
                    # 检查版本号是否一致
                    versions = set(v for _, v in versioned)
                    if len(versions) == 1:
                        print(f"   版本号: {versions.pop()}")
                        print(f"   资源数: {len(versioned)} 个")
                    else:
                        print(f"   ⚠️  发现多个版本号: {', '.join(versions)}")
                        print(f"   资源数: {len(versioned)} 个")
                else:
                    print(f"   📋 无本地静态资源")
                print()
                
        except Exception as e:
            print(f"❌ 处理 {html_file.name} 时出错: {e}")
            all_valid = False
    
    # 输出统计信息
    print("=" * 60)
    print("📊 统计信息")
    print("=" * 60)
    print(f"HTML文件总数: {stats['total_files']}")
    print(f"已添加版本号的资源: {stats['versioned_resources']}")
    print(f"缺少版本号的资源: {stats['unversioned_resources']}")
    print()
    
    if all_valid and stats['versioned_resources'] > 0:
        print("✅ 所有文件都正确配置了缓存破坏")
        return True
    elif stats['unversioned_resources'] > 0:
        print("❌ 发现未添加版本号的资源")
        print("   请运行: python scripts/add_cache_buster.py")
        return False
    else:
        print("⚠️  未找到需要添加版本号的资源")
        return True

def check_version_consistency():
    """检查所有HTML文件使用的版本号是否一致"""
    
    html_files = list(STATIC_DIR.glob("*.html"))
    all_versions = set()
    
    versioned_pattern = r'\?v=([^"]*)'
    
    for html_file in html_files:
        try:
            with open(html_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            versions = re.findall(versioned_pattern, content)
            all_versions.update(versions)
            
        except Exception:
            pass
    
    print("=" * 60)
    print("🔖 版本号一致性检查")
    print("=" * 60)
    
    if not all_versions:
        print("⚠️  未找到版本号")
    elif len(all_versions) == 1:
        print(f"✅ 所有文件使用统一版本号: {all_versions.pop()}")
    else:
        print(f"⚠️  发现多个版本号:")
        for version in sorted(all_versions):
            print(f"   - {version}")
        print("\n💡 建议重新运行脚本统一版本号:")
        print("   python scripts/add_cache_buster.py")
    
    print()

def main():
    print()
    valid = verify_cache_busters()
    check_version_consistency()
    
    if valid:
        print("🎉 验证通过！缓存破坏配置正确。")
    else:
        print("⚠️  需要修复缓存破坏配置。")
        exit(1)

if __name__ == "__main__":
    main()
