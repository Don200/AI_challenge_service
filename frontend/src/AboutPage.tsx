import React from 'react';

type AboutPageProps = {
  darkMode: boolean;
};

const Card = ({
  title,
  description,
  icon,
  darkMode,
}: {
  title: string;
  description: string;
  icon: string;
  darkMode: boolean;
}) => (
  <div
    style={{
      borderRadius: '18px',
      padding: '24px',
      background: darkMode ? '#0f172a' : '#ffffff',
      border: `1px solid ${darkMode ? '#1e3a8a' : '#e2e8f0'}`,
      boxShadow: darkMode ? '0 10px 30px rgba(15,23,42,0.4)' : '0 15px 35px rgba(15,23,42,0.08)',
      display: 'flex',
      flexDirection: 'column',
      gap: '12px',
      transition: 'transform 0.2s ease',
    }}
  >
    <div style={{ fontSize: '32px' }}>{icon}</div>
    <div style={{ fontSize: '18px', fontWeight: 700, color: darkMode ? '#f8fafc' : '#0f172a' }}>{title}</div>
    <p style={{ margin: 0, fontSize: '15px', lineHeight: 1.6, color: darkMode ? '#cbd5f5' : '#475569' }}>
      {description}
    </p>
  </div>
);

const AboutPage: React.FC<AboutPageProps> = ({ darkMode }) => {
  const bg = darkMode ? '#020617' : '#f5f6fb';
  const text = darkMode ? '#f8fafc' : '#0f172a';
  const muted = darkMode ? '#94a3b8' : '#5f6b7c';

  return (
    <div
      style={{
        minHeight: 'calc(100vh - 64px)',
        padding: '48px 32px 80px',
        background: bg,
        color: text,
      }}
    >
      <section
        style={{
          maxWidth: '960px',
          margin: '0 auto 48px',
          padding: '48px',
          borderRadius: '32px',
          background: darkMode
            ? 'linear-gradient(135deg, rgba(37,99,235,0.2), rgba(99,102,241,0.1))'
            : 'linear-gradient(135deg, #eef2ff, #e0f2fe)',
          border: darkMode ? '1px solid rgba(59,130,246,0.3)' : '1px solid #dbeafe',
          textAlign: 'center',
        }}
      >
        <p style={{ letterSpacing: '0.2em', fontSize: '12px', color: muted, textTransform: 'uppercase', marginBottom: '16px' }}>
          О сервисе
        </p>
        <h1 style={{ fontSize: '36px', margin: '0 0 16px', lineHeight: 1.2 }}>
          Система улучшения электронного фармацевта
        </h1>
        <p style={{ fontSize: '17px', lineHeight: 1.7, margin: 0, color: muted }}>
          Система автоматически оценивает подсказки AI ассистента и помогает улучшить их. 
        </p>
      </section>

      <section style={{ maxWidth: '1080px', margin: '0 auto 48px' }}>
        <p style={{ letterSpacing: '0.2em', fontSize: '12px', color: muted, textTransform: 'uppercase', marginBottom: '16px' }}>
          Возможности
        </p>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
            gap: '20px',
          }}
        >
          <Card
            icon="🧠"
            title="Интегрированный AI-судья"
            description="Каждая подсказка мгновенно оценивается по релевантности, корректности и полноте."
            darkMode={darkMode}
          />
          <Card
            icon="🔄"
            title="Улучшение подсказки"
            description="Если метрики неудовлетворительные, то фармацевт может улучшить подсказку: дополнительный контекст оценок, RAG-поиск, внутренние данные усиливают подсказку."
            darkMode={darkMode}
          />
          <Card
            icon="📊"
            title="Демонстрация улучшений"
            description="Интерфейс показывает качество 'до' и 'после', рост использования подсказок и наглядно объясняет, какие правки внесла система."
            darkMode={darkMode}
          />
          <Card
            icon="📦"
            title="Внутренние источники"
            description="При запросах про наличие или доставку система автоматически подключает реальные данные аптечной сети и объясняет, что использовало."
            darkMode={darkMode}
          />
          <Card
            icon="🔍"
            title="Интерпретируемость оценки"
            description="Каждая метрика сопровождается объяснением: почему релевантность просела, где не хватило корректности, какие источники использовал AI."
            darkMode={darkMode}
          />
          <Card
            icon="⭐"
            title="Обратная связь операторов"
            description="Фармацевты отмечают, какую подсказку выбрали и была ли она полезна - система накапливает фидбек."
            darkMode={darkMode}
          />
        </div>
      </section>

      <section
        style={{
          maxWidth: '960px',
          margin: '0 auto 48px',
          borderRadius: '24px',
          padding: '32px',
          background: darkMode ? '#0f172a' : '#ffffff',
          border: `1px solid ${darkMode ? '#1f2a44' : '#e2e8f0'}`,
        }}
      >
        <p style={{ letterSpacing: '0.2em', fontSize: '12px', color: muted, textTransform: 'uppercase', marginBottom: '16px' }}>
          Как это работает
        </p>
        <div style={{ display: 'grid', gap: '16px' }}>
          {[
            {
              title: '1. Загрузка диалога',
              text: 'Фармацевт вводит историю общения и последний вопрос клиента — например, про аналоги мезима или противопоказания Но-шпы.',
            },
            {
              title: '2. Судья оценивает подсказку',
              text: 'Объединённый AI-судья решает, использует ли оператор подсказку и достаточно ли она релевантна, корректна и полна.',
            },
            {
              title: '3. Переписывание и объяснение',
              text: 'Если нужно, включается RAG, внутренние системы. Мы показываем «до/после» и объясняем, что именно система добавила.',
            },
            {
              title: '4. Обратная связь и экспорты',
              text: 'Оператор может оценить подсказку, оставить отзыв по источнику и выгрузить данные для продукта или аналитики.',
            },
            {
              title: '5. Сбор пользовательских оценок',
              text: 'Мы накапливаем выбор оператора (новая/старая/равноценно) и полезность подсказки, чтобы улучшать модели и метрики.',
            },
          ].map((step, idx) => (
            <div
              key={step.title}
              style={{
                display: 'flex',
                gap: '16px',
                alignItems: 'flex-start',
              }}
            >
              <div
                style={{
                  width: '36px',
                  height: '36px',
                  borderRadius: '12px',
                  background: darkMode ? '#1e3a8a' : '#e0e7ff',
                  color: darkMode ? '#e0e7ff' : '#1e3a8a',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontWeight: 700,
                }}
              >
                {idx + 1}
              </div>
              <div>
                <div style={{ fontWeight: 600, marginBottom: '6px' }}>{step.title}</div>
                <div style={{ color: muted, lineHeight: 1.6, fontSize: '15px' }}>{step.text}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

    </div>
  );
};

export default AboutPage;
