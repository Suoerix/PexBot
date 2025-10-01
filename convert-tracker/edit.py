import pywikibot
from pywikibot import pagegenerators, textlib
import re
import opencc

class SimplifiedFixerBot(pywikibot.Bot):
    def __init__(self, auto_fix=False, **kwargs):
        super().__init__(**kwargs)
        self.converter = opencc.OpenCC('t2s')  # 繁体转简体转换器
        self.simplified_tags = {'zh-cn', 'zh-hans', 'zh-sg', 'zh-my'}
        self.auto_fix = auto_fix  # 新增自动修复开关
        self.modifications = 0

    def treat(self, page):
        """处理每个页面的主函数"""
        if not page.exists() or page.isRedirectPage():
            return

        try:
            original_text = page.get()
            new_text = original_text
        except pywikibot.Error as e:
            pywikibot.error(f"获取页面内容失败：{e}")
            return

        # 重置修改计数器
        self.modifications = 0

        # 处理noteta模板
        new_text = self.process_noteta_templates(new_text)
        # 处理转换标记
        new_text = self.process_conversion_marks(new_text)

        # 如果有修改且开启自动修复
        if self.modifications > 0 and self.auto_fix:
            self.save_modifications(page, original_text, new_text)

    def process_noteta_templates(self, text):
        """处理noteta模板的自动修复"""
        templates = textlib.extract_templates_and_params(text)
        for template, params in reversed(templates):  # 反向处理保证替换顺序正确
            if template.lower() != 'noteta':
                continue

            for key, value in params.items():
                if key.lower() in self.simplified_tags:
                    converted = self.converter.convert(value)
                    if converted != value.strip():
                        # 构造替换模式
                        pattern = re.escape(value)
                        replacement = converted
                        # 处理可能的空白字符
                        text = re.sub(rf'(\|\s*{key}\s*=\s*){pattern}', 
                                     rf'\1{replacement}', text, flags=re.IGNORECASE)
                        self.modifications += 1
                        pywikibot.output(f"修复noteta模板参数{key}：{value} → {converted}")

        return text

    def process_conversion_marks(self, text):
        """处理转换标记的自动修复"""
        def convert_mark(match):
            content = match.group(1)
            parts = content.split(';')
            new_parts = []
            for part in parts:
                if ':' not in part:
                    new_parts.append(part)
                    continue
                lang, text_part = part.split(':', 1)
                lang = lang.strip().lower()
                if lang in self.simplified_tags:
                    converted = self.converter.convert(text_part)
                    if converted != text_part.strip():
                        self.modifications += 1
                        pywikibot.output(f"修复转换标记{lang}：{text_part.strip()} → {converted}")
                        new_parts.append(f"{lang}:{converted}")
                    else:
                        new_parts.append(part)
                else:
                    new_parts.append(part)
            return '-{' + ';'.join(new_parts) + '}-'

        # 使用正则表达式替换处理所有转换标记
        return re.sub(r'(?s)-\{(.+?)\}-', convert_mark, text)

    def save_modifications(self, page, original_text, new_text):
        """保存页面修改"""
        try:
            # 防止空白修改
            if original_text.strip() == new_text.strip():
                return

            # 生成编辑摘要
            summary = f"机器人：转换简体转换规则中的繁体字（{self.modifications}处修改）"
            
            # 提交修改
            page.put(new_text, summary=summary)
            pywikibot.output(f"成功更新页面：{page.title()}")

        except pywikibot.EditConflict as e:
            pywikibot.error(f"编辑冲突：{e}")
        except pywikibot.LockedPage as e:
            pywikibot.error(f"页面被锁定：{e}")
        except pywikibot.Error as e:
            pywikibot.error(f"保存失败：{e}")

def main():
    # 添加命令行参数支持
    options = {}
    local_args = pywikibot.handle_args()
    for arg in local_args:
        if arg == '-auto':
            options['auto_fix'] = True

    site = pywikibot.Site('zh', 'wikipedia')
    site.login()

    # 创建页面生成器（示例使用最近更改页面）
    generator = pagegenerators.RecentChangesPageGenerator(site=site, total=5000)
    
    bot = SimplifiedFixerBot(generator=generator, **options)
    bot.run()

if __name__ == '__main__':
    main()