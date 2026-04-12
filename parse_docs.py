#!/usr/bin/env python3
import os
import re
from pathlib import Path


class DocumentParser:
    def __init__(self, docs_dir):
        self.docs_dir = Path(docs_dir)
        self.db_dir = self.docs_dir.parent / "db"
        self.exclude_file = "语法.markdown"
        self.supported_extensions = {".txt", ".md", ".markdown"}
        self.stats = {
            "total_files": 0,
            "successfully_parsed": 0,
            "failed": 0,
            "total_entries": 0
        }
        self.errors = []
        # 存储各类数据
        self.words_data = {}
        self.sentences_data = {}
        self.phrases_data = {}

    def is_supported_file(self, file_path):
        ext = file_path.suffix.lower()
        return ext in self.supported_extensions and file_path.name != self.exclude_file

    def get_document_type(self, file_path):
        name = file_path.stem
        if "单词" in name:
            return "单词"
        elif "句子" in name:
            return "句子"
        elif "词组" in name:
            return "词组"
        else:
            return "其他"

    def extract_entries(self, content, doc_type):
        entries = {}
        lines = content.split('\n')
        current_entry = None
        current_content = []
        in_bold_pattern = re.compile(r'^\s*\d+\.\s*\*\*(.*?)\*\*(.*)')
        
        for line in lines:
            line = line.rstrip()
            bold_match = in_bold_pattern.match(line)
            
            if bold_match:
                if current_entry:
                    entries[current_entry] = '\n'.join(current_content).strip()
                    self.stats["total_entries"] += 1
                current_entry = bold_match.group(1).strip()
                current_content = []
                remaining_text = bold_match.group(2).strip()
                if remaining_text:
                    current_content.append(remaining_text)
            elif current_entry:
                if line.strip() or current_content:
                    current_content.append(line)
        
        if current_entry:
            entries[current_entry] = '\n'.join(current_content).strip()
            self.stats["total_entries"] += 1
        
        return entries

    def parse_file(self, file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            doc_type = self.get_document_type(file_path)
            entries = self.extract_entries(content, doc_type)
            
            # 根据文档类型存储到相应的字典
            if doc_type == "单词":
                self.words_data.update(entries)
            elif doc_type == "句子":
                self.sentences_data.update(entries)
            elif doc_type == "词组":
                self.phrases_data.update(entries)
            
            return True, len(entries)
        except Exception as e:
            self.errors.append(f"Error parsing {file_path.name}: {str(e)}")
            return False, 0

    def escape_sql(self, text):
        """转义SQL字符串中的特殊字符"""
        if not text:
            return ""
        return text.replace("'", "''")

    def generate_sql(self):
        """生成SQL文件内容"""
        sql_lines = []
        
        # 添加表结构
        sql_lines.append("-- D1数据库初始化")
        sql_lines.append("")
        sql_lines.append("-- 创建表结构")
        sql_lines.append("CREATE TABLE IF NOT EXISTS words (")
        sql_lines.append("  id INTEGER PRIMARY KEY AUTOINCREMENT,")
        sql_lines.append("  key TEXT UNIQUE NOT NULL,")
        sql_lines.append("  content TEXT NOT NULL,")
        sql_lines.append("  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        sql_lines.append(");")
        sql_lines.append("CREATE INDEX IF NOT EXISTS idx_words_key ON words(key);")
        sql_lines.append("")
        sql_lines.append("CREATE TABLE IF NOT EXISTS sentences (")
        sql_lines.append("  id INTEGER PRIMARY KEY AUTOINCREMENT,")
        sql_lines.append("  key TEXT UNIQUE NOT NULL,")
        sql_lines.append("  content TEXT NOT NULL,")
        sql_lines.append("  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        sql_lines.append(");")
        sql_lines.append("CREATE INDEX IF NOT EXISTS idx_sentences_key ON sentences(key);")
        sql_lines.append("")
        sql_lines.append("CREATE TABLE IF NOT EXISTS phrases (")
        sql_lines.append("  id INTEGER PRIMARY KEY AUTOINCREMENT,")
        sql_lines.append("  key TEXT UNIQUE NOT NULL,")
        sql_lines.append("  content TEXT NOT NULL,")
        sql_lines.append("  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
        sql_lines.append(");")
        sql_lines.append("CREATE INDEX IF NOT EXISTS idx_phrases_key ON phrases(key);")
        sql_lines.append("")
        
        # 生成单词插入语句
        if self.words_data:
            sql_lines.append("-- 插入单词数据")
            sql_lines.append("DELETE FROM words;")
            for key, content in self.words_data.items():
                escaped_key = self.escape_sql(key)
                escaped_content = self.escape_sql(content)
                sql_lines.append(f"INSERT OR IGNORE INTO words (key, content) VALUES ('{escaped_key}', '{escaped_content}');")
            sql_lines.append("")
        
        # 生成句子插入语句
        if self.sentences_data:
            sql_lines.append("-- 插入句子数据")
            sql_lines.append("DELETE FROM sentences;")
            for key, content in self.sentences_data.items():
                escaped_key = self.escape_sql(key)
                escaped_content = self.escape_sql(content)
                sql_lines.append(f"INSERT OR IGNORE INTO sentences (key, content) VALUES ('{escaped_key}', '{escaped_content}');")
            sql_lines.append("")
        
        # 生成词组插入语句
        if self.phrases_data:
            sql_lines.append("-- 插入词组数据")
            sql_lines.append("DELETE FROM phrases;")
            for key, content in self.phrases_data.items():
                escaped_key = self.escape_sql(key)
                escaped_content = self.escape_sql(content)
                sql_lines.append(f"INSERT OR IGNORE INTO phrases (key, content) VALUES ('{escaped_key}', '{escaped_content}');")
            sql_lines.append("")
        
        sql_lines.append("-- 完成初始化")
        sql_lines.append("SELECT 'Database initialized successfully' AS status;")
        
        return '\n'.join(sql_lines)

    def save_sql(self):
        """保存SQL文件"""
        self.db_dir.mkdir(exist_ok=True)
        sql_content = self.generate_sql()
        sql_file = self.db_dir / "init.sql"
        
        with open(sql_file, 'w', encoding='utf-8') as f:
            f.write(sql_content)
        
        return sql_file

    def run(self):
        print(f"开始解析目录: {self.docs_dir}")
        print(f"输出目录: {self.db_dir}")
        print(f"排除文件: {self.exclude_file}")
        print("-" * 50)
        
        for root, dirs, files in os.walk(self.docs_dir):
            for filename in files:
                file_path = Path(root) / filename
                if self.is_supported_file(file_path):
                    self.stats["total_files"] += 1
                    print(f"正在处理: {file_path.name}")
                    
                    success, entry_count = self.parse_file(file_path)
                    
                    if success:
                        self.stats["successfully_parsed"] += 1
                        print(f"  ✓ 成功解析, 提取 {entry_count} 条内容")
                    else:
                        self.stats["failed"] += 1
                        print(f"  ✗ 解析失败")
        
        # 生成并保存SQL文件
        if self.stats["total_entries"] > 0:
            sql_file = self.save_sql()
            print(f"\n✓ SQL文件已生成: {sql_file}")
        
        print("-" * 50)
        self.print_report()

    def print_report(self):
        print("\n处理完成报告:")
        print("=" * 50)
        print(f"总文件数: {self.stats['total_files']}")
        print(f"成功解析: {self.stats['successfully_parsed']}")
        print(f"解析失败: {self.stats['failed']}")
        print(f"提取内容总条数: {self.stats['total_entries']}")
        print(f"单词数: {len(self.words_data)}")
        print(f"句子数: {len(self.sentences_data)}")
        print(f"词组数: {len(self.phrases_data)}")
        
        if self.errors:
            print("\n错误详情:")
            for error in self.errors:
                print(f"  - {error}")


def main():
    # 使用相对路径，兼容本地和GitHub Actions环境
    script_dir = Path(__file__).parent
    docs_dir = script_dir / "docs"
    parser = DocumentParser(docs_dir)
    parser.run()


if __name__ == "__main__":
    main()