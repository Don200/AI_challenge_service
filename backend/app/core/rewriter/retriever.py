import requests
from bs4 import BeautifulSoup
import json
from typing import List, Dict
from bs4 import BeautifulSoup
import re
from typing import List, Set
import requests

from ddgs import DDGS

from bs4 import BeautifulSoup
import re
from typing import List, Dict, Tuple

import requests
import re
from bs4 import BeautifulSoup
import logging
logger = logging.getLogger(__name__)

WHITELIST = [
    # "https://www.eapteka.ru/",
    "https://www.vidal.ru/",
    "https://gorzdrav.org/",
    "https://www.rlsnet.ru/",
    "https://366.ru/",
    "https://apteka.ru/",
    "https://zdravcity.ru/"
    "https://www.msdmanuals.com/ru",
    "https://www.rusmedserv.com/",
    "https://medum.ru/no-shpa-analogi",
    # "https://health.mail.ru"
]

HEADER_KW = [
    "аналог", "противопоказан", "дозиров", "способ применения", "показания", "состав", "побочн", "(детям|детей)", "беременн", "веществ", "фармакологическое действие", "фармакокинетика", "взаимодейств",  "произодитель"
]

def has_mixed_cases(word):
    lower = False
    for char in word:
        if char.islower():
            lower = True
        if char.isupper():
            if lower:
                return True
    return False


class Retriever:
    def __init__(self,
                 whitelist: List[str]=WHITELIST,
                 max_chunk_length: int = 2000,
                 max_mixed_case_ratio: float = 0.5,
                 min_paragraph_length: int = 50,
                 max_special_chars_ratio: float = 0.3,
                 min_word_length: int = 3,
                 use_enhanced_extractor: bool = False,
                 sort_by_relevance: bool = False,
                 remove_boilerplate: bool = True,
                 ):
        self.ddgs = DDGS()
        self.whitelist = whitelist
        self.whitelist_string = self.get_whitelist_string()
        self.max_chunk_length = max_chunk_length
        self.max_mixed_case_ratio = max_mixed_case_ratio
        self.min_paragraph_length = min_paragraph_length
        self.max_special_chars_ratio = max_special_chars_ratio
        self.min_word_length = min_word_length
        self.use_enhanced_extractor = use_enhanced_extractor
        self.do_sort_by_relevance = sort_by_relevance
        self.do_remove_boilerplate = remove_boilerplate

    def get_whitelist_string(self) -> str:
        return " OR ".join(f"site:{url}" for url in self.whitelist)

    def format_query(self, query: str) -> str:
        return f"({self.whitelist_string}) {query.lower()}".strip()

    def search_duckduckgo(self, query: str, max_results: int = 5) -> List[Dict]:
        """
        Search DuckDuckGo for relevant information
        """
        try:
            results = []
            search_results = self.ddgs.text(query, region="ru-ru", max_results=max_results)

            for result in search_results:
                results.append({
                    'title': result.get('title', ''),
                    'url': result.get('href', ''),
                    'snippet': result.get('body', '')
                })

            return results
        except Exception as e:
            print(f"Search error: {e}")
            return []


    def extract_clean_content(self, html_content: str) -> str:
        """
        Extract clean content from HTML using multiple strategies
        """
        soup = BeautifulSoup(html_content, 'html.parser')

        # Remove unwanted elements
        for element in soup(['script', 'style', 'nav', 'header', 'footer', 'aside',
                            'form', 'button', 'input', 'select', 'textarea']):
            element.decompose()

        # Remove elements with common navigation/menu classes
        navigation_patterns = ['nav', 'menu', 'sidebar', 'breadcrumb', 'pagination',
                            'header', 'footer', 'ads', 'advertisement', 'banner']

        for pattern in navigation_patterns:
            for element in soup.find_all(class_=re.compile(pattern, re.I)):
                element.decompose()
            for element in soup.find_all(id=re.compile(pattern, re.I)):
                element.decompose()

        # Find main content areas
        content_selectors = [
            'main', '.main', 'article', '.content', '.main-content', '.post-content',
            '#content', '#main', '.article', '[role="main"]', '.body__content'
        ]

        main_content = None
        for selector in content_selectors:
            main_content = soup.select_one(selector)
            if main_content:
                break

        # Use the main content if found, otherwise use body
        content_element = main_content if main_content else soup.find('body')

        if not content_element:
            return ""

        # Extract text with paragraph preservation
        paragraphs = []
        for element in content_element.find_all(['p', 'a', 'div', 'section', 'article']):
            text = element.get_text(strip=True)
            # if (len(text) >= min_text_length and
            if not self.do_remove_boilerplate or not self.is_boilerplate_text(text):
                if len(paragraphs) > 0:
                    prev_paragraph = paragraphs[-1]
                    if len(prev_paragraph) < self.min_paragraph_length or element.name == "p": #and "\n" not in prev_paragraph:
                        paragraphs[-1] += '\n' + text
                    else:
                        paragraphs.append(text)
                else:
                    paragraphs.append(text)


        # # Fallback: if no good paragraphs found, get all text
        # if not paragraphs:
        #     text = content_element.get_text()
        #     paragraphs = [p.strip() for p in text.split('\n') if len(p.strip()) >= min_text_length]

        paragraphs = list(set(paragraphs))

        return paragraphs

    def get_mixed_cases_ratio(self, text):
        mixed_cases = 0
        words = text.split()
        for word in words:
            if has_mixed_cases(word):
                mixed_cases += 1
        return mixed_cases/len(words) if words else 0.0

    def is_boilerplate_text(self, text: str) -> bool:
        """
        Identify and filter out boilerplate/navigation text
        """
        boilerplate_patterns = [
            r'вход|регистрация|зарегистрироваться|войти',
            r'избранное|поделиться|share|follow',
            r'реклама|advertisement|ads',
            r'новости|пресс-релиз|мероприятия',
            r'навигация|меню|navigation|menu',
            r'copyright|все права защищены',
            r'политика|конфиденциальност|обработки данных',
            r'условия использования',
            r'подписаться|subscribe',
            r'свяжитесь с нами|контакты|обнаружили ошибку',
            r'главная|о нас|о компании',
            r'каталог|товары|продукция',
            r'корзина|покупки|доставка',
            r'поиск|search',
            r'cookie',
            r'copyright|©'
            r'^[^a-zA-Zа-яА-Я]*$',  # Only symbols/numbers
        ]

        text_lower = text.lower()

        # Check for boilerplate patterns
        for pattern in boilerplate_patterns:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True

        # Check for very short text with many special characters
        if len(text) < self.min_paragraph_length and len(re.findall(r'[^\w\s]', text)) > len(text) * self.max_special_chars_ratio:
            return True

        if self.get_mixed_cases_ratio(text) > self.max_mixed_case_ratio:
            return True

        return False

    def sort_by_relevance(self, paragraphs: List[str], query):
        query_words = set(re.findall(r'\w+', query.lower()))
        scored_paragraphs = []
        for para in paragraphs:
            score = 0
            for qw in query_words:
                if len(qw) >= self.min_word_length and qw in para.lower():
                    score += 1
            scored_paragraphs.append((score, para))
        # Sort by score, descending
        scored_paragraphs.sort(reverse=True)
        print(scored_paragraphs)
        return [p[1] for p in scored_paragraphs]

    def get_kw_blocks(self, soup, kw):
        blocks = []
        h_headers = soup.find_all(['h3', 'h2'], string=re.compile(kw, re.IGNORECASE))
        p_headers = soup.find_all(['p'], class_=re.compile('h3', re.IGNORECASE), string_re=re.compile(kw, re.IGNORECASE)) + soup.find_all(['p'], class_=re.compile('h2', re.IGNORECASE), string_re=re.compile(kw, re.IGNORECASE))
        headers = h_headers + p_headers

        for header in headers:
            parent_block = header.find_parent()
            parent_text = parent_block.get_text(strip=True) if parent_block else ''
            sibling_block = parent_block.find_next_sibling()
            sibling_text = sibling_block.get_text(strip=True) if sibling_block else ''
            text_block = f"{parent_text} {sibling_text}"
            blocks.append(text_block)
        return sorted(blocks, key=len)

    def enhanced_extract_content(self, html_content: str, query: str) -> str:
        paragraphs = []
        soup = BeautifulSoup(html_content, 'html.parser')
        for kw in HEADER_KW:
            if re.search(kw, query):
                paragraphs.extend(self.get_kw_blocks(soup, kw))
        kw_text = '\n'.join(paragraphs)
        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = kw_text + ' '.join(chunk for chunk in chunks if chunk)
        return text

    def simple_extract_content(self, html_content: str) -> str:
        soup = BeautifulSoup(html_content, 'html.parser')
        for script in soup(["script", "style"]):
            script.decompose()

            text = soup.get_text()

            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
        return text


    def extract_content_from_url(self, url: str, query: str) -> str:
            """
            Extract main content from a webpage
            """
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
                response = requests.get(url, headers=headers, timeout=10)
                response.raise_for_status()

                if self.use_enhanced_extractor:
                    logger.info(f'self.use_enhanced_extractor: {self.use_enhanced_extractor}')
                    return self.enhanced_extract_content(response.content, query)
                return self.simple_extract_content(response.content)

            except Exception as e:
                print(f"Error extracting content from {url}: {e}")
                return ""

    def retrieve_information(self, query: str, max_search_results: int = 3, extract_content: bool = False) -> List[Dict]:
        """
        Retrieve information for RAG
        """
        raw_query = query
        query = self.format_query(raw_query)
        search_results = self.search_duckduckgo(query, max_results=max_search_results)
        if extract_content:
            processed_results = []
            for result in search_results:
                content = self.extract_content_from_url(result['url'], raw_query)[:self.max_chunk_length]
                if content:
                    result['content'] = content
                    processed_results.append(result)
                else:
                    print(result)
                    print(content)
        else:
            processed_results = search_results

        return processed_results