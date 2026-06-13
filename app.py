import os
import pandas as pd
from datetime import datetime, timedelta
import streamlit as st

# Importações do ReportLab
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# ==========================================
# 1. FUNÇÕES AUXILIARES DE FORMATAÇÃO E CÁLCULO
# ==========================================

def calcular_imc(peso, altura):
    return peso / (altura ** 2)

def formatar_pace(minutos_por_km):
    minutos = int(minutos_por_km)
    segundos = int(round((minutos_por_km - minutos) * 60))
    if segundos == 60:
        minutos += 1
        segundos = 0
    return f"{minutos}:{segundos:02d}"

def converter_segundos_para_tempo_str(total_segundos):
    horas = int(total_segundos // 3600)
    minutos = int((total_segundos % 3600) // 60)
    segundos = int(total_segundos % 60)
    if horas > 0:
        return f"{horas}h {minutos:02d}m {segundos:02d}s"
    return f"{minutos:02d}:{segundos:02d}"

def avaliar_perfil(imc, gordura_corporal):
    if imc >= 30 or gordura_corporal > 25:
        return "Iniciante / Foco em Redução de Impacto", 0.75
    elif 25 <= imc < 30 or 18 <= gordura_corporal <= 25:
        return "Intermediário / Transição e Fortalecimento", 1.0
    else:
        return "Avançado / Foco em Volume de Endurance", 1.25

# ==========================================
# 2. MOTOR DE PREDIÇÃO DE RITMO ADAPTATIVO (RIEGEL MODIFICADO)
# ==========================================

def calcular_zonas_ritmo_dinamico(tempo_ref_minutos, distancia_ref_km, distancia_meta_km):
    # Riegel adaptado para a distância alvo selecionada pelo usuário
    tempo_meta_min = tempo_ref_minutos * ((distancia_meta_km / distancia_ref_km) ** 1.06)
    pace_meta_min = tempo_meta_min / distancia_meta_km
    pace_ref_min = tempo_ref_minutos / distancia_ref_km
    
    # Ajusta as zonas de forma coerente com o tamanho da meta
    if distancia_meta_km <= 5:
        z1 = pace_meta_min + 1.5   # Rodagem bem leve para iniciantes
        z2 = pace_meta_min + 0.5   # Ritmo de endurance adaptativo
        z3 = pace_meta_min         # Ritmo da meta (tempo run)
        z4 = pace_ref_min - 0.25   # Velocidade pura
    else:
        z1 = pace_meta_min + 1.0   # Z1 Leve
        z2 = pace_meta_min         # Z2 Ritmo de Prova
        z3 = pace_ref_min + 0.25   # Z3 Limiar
        z4 = pace_ref_min - 0.50   # Z4 Tiros
        
    return {
        "Pace Ref": formatar_pace(pace_ref_min),
        "Tempo Previsto Meta": converter_segundos_para_tempo_str(tempo_meta_min * 60),
        "Pace Meta Medio": formatar_pace(pace_meta_min),
        "Z1_Leve": z1,        
        "Z2_Meta": z2,          
        "Z3_Limiar": z3,          
        "Z4_Tiro": z4             
    }

# ==========================================
# 3. GERADOR DINÂMICO DE PLANILHA ADAPTATIVA
# ==========================================

def gerar_cronograma_treino_dinamico(distancia_meta, fator_volume, zonas_ritmo):
    data_inicio = datetime.now()
    treinos_lista = []
    
    # Define frações da meta para os treinos de meio de semana baseados no condicionamento do atleta
    multiplicador_volume = 0.8 if fator_volume < 1.0 else (1.0 if fator_volume == 1.0 else 1.2)
    
    # Distâncias base calculadas dinamicamente (nunca menores que 400m para tiros ou 1km para rodagem)
    dist_leve = max(1.0, round((distancia_meta * 0.4) * multiplicador_volume, 1))
    dist_tempo = max(1.0, round((distancia_meta * 0.5) * multiplicador_volume, 1))
    
    # Estruturação flexível da rotina semanal
    if fator_volume < 1.0:
        esquema_semana = [
            ("Segunda", "Descanso Total", "Recuperação passiva. Foco em hidratação."),
            ("Terça", f"Corrida Leve - {dist_leve} km", f"Ritmo em Z1 (Pace: {formatar_pace(zonas_ritmo['Z1_Leve'])})"),
            ("Quarta", "Fortalecimento Funcional", "Foco em Core e pernas (redução de impacto)."),
            ("Quinta", "Corrida Intervalada", f"Aquecimento + 4x 400m rápidos em Z4 ({formatar_pace(zonas_ritmo['Z4_Tiro'])})"),
            ("Sexta", "Descanso Ativo", "Alongamento leve ou caminhada recreativa."),
            ("Sábado", "Treino Longo", f"Ritmo estável e controlado em Z1 ({formatar_pace(zonas_ritmo['Z1_Leve'])})."),
            ("Domingo", "Descanso Total", "Assimilação do estresse da semana.")
        ]
    elif fator_volume == 1.0:
        esquema_semana = [
            ("Segunda", "Descanso Total", "Recuperação muscular obrigatória."),
            ("Terça", f"Corrida Leve - {dist_leve} km", f"Rodagem estrutural básica em Z1 ({formatar_pace(zonas_ritmo['Z1_Leve'])})."),
            ("Quarta", "Musculação Estrutural", "Treino de força focado em membros inferiores."),
            ("Quinta", f"Tempo Run - {dist_tempo} km", f"Corrida contínua firme em ritmo Z3 ({formatar_pace(zonas_ritmo['Z3_Limiar'])})."),
            ("Sexta", "Corrida Regenerativa", "15 a 20 min de trote extremamente leve e relaxado."),
            ("Sábado", "Treino Longo", f"Volume adaptativo focado em constância em Z1 ({formatar_pace(zonas_ritmo['Z1_Leve'])})."),
            ("Domingo", "Descanso Total", "Dia de regeneração e repouso absoluto.")
        ]
    else:
        esquema_semana = [
            ("Segunda", "Descanso Ativo", "30 minutos de mobilidade ou natação leve."),
            ("Terça", f"Corrida Moderada - {dist_tempo} km", f"Rodagem firme em ritmo de meta Z2 ({formatar_pace(zonas_ritmo['Z2_Meta'])})."),
            ("Quarta", "Força e Potência Muscular", "Trabalho resistido focado em economia de corrida."),
            ("Quinta", "Intervalado de VO2 Máx", f"2km aquec. + 5x 600m a 1000m em Z4 ({formatar_pace(zonas_ritmo['Z4_Tiro'])})"),
            ("Sexta", f"Corrida Leve - {dist_leve} km", f"Rodagem regenerativa em Z1 ({formatar_pace(zonas_ritmo['Z1_Leve'])})."),
            ("Sábado", "Treino Longo", f"Simulação de ritmo e distância incremental."),
            ("Domingo", "Descanso Total", "Descanso absoluto para reconstrução.")
        ]

    dia_atual = data_inicio
    
    # Progressão geométrica simples para construir o Treino Longo ao longo das 4 semanas
    for semana in range(1, 5):
        # Semana 1 começa com 60% da meta, progredindo até atingir ou aproximar-se da meta na Semana 4
        fator_progressao = 0.6 + (semana - 1) * 0.13
        distancia_longo = max(1.0, round(distancia_meta * fator_progressao, 1))
        
        for dia_nome, atividade, orientacao in esquema_semana:
            if "Treino Longo" in atividade:
                atividade_final = f"Treino Longo - {distancia_longo} km"
                # Orientação específica baseada na semana
                if semana == 4:
                    orientacao_final = f"Ápice do ciclo! {orientacao} Mantenha o foco mental."
                else:
                    orientacao_final = orientacao
            else:
                atividade_final = atividade
                orientacao_final = orientacao
                
            treinos_lista.append({
                "Data": dia_atual.strftime("%d/%m/%Y"),
                "Dia da Semana": dia_nome,
                "Treino": atividade_final,
                "Orientação": orientacao_final
            })
            dia_atual += timedelta(days=1)
            
    return pd.DataFrame(treinos_lista)

# ==================================================
# 4. CONSTRUÇÃO DO PDF VIA REPORTLAB
# ==================================================

def exportar_para_pdf(filename, peso, altura, imc, class_imc, gordura, class_gordura, perfil, zonas, df_planilha, dist_meta):
    doc = SimpleDocTemplate(filename, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'TitleStyle', parent=styles['Heading1'], fontName='Helvetica-Bold', fontSize=18,
        textColor=colors.HexColor('#1a365d'), spaceAfter=4, alignment=1
    )
    subtitle_style = ParagraphStyle(
        'SubTitleStyle', parent=styles['Normal'], fontName='Helvetica-Oblique', fontSize=10,
        textColor=colors.HexColor('#4a5568'), spaceAfter=12, alignment=1
    )
    section_style = ParagraphStyle(
        'SectionStyle', parent=styles['Heading2'], fontName='Helvetica-Bold', fontSize=11,
        textColor=colors.HexColor('#2b6cb0'), spaceBefore=8, spaceAfter=4
    )
    body_style = ParagraphStyle(
        'BodyStyle', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5,
        textColor=colors.HexColor('#2d3748'), leading=11
    )
    header_table_style = ParagraphStyle(
        'HeaderTableStyle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9,
        textColor=colors.white
    )
    disclaimer_style = ParagraphStyle(
        'DisclaimerStyle', parent=styles['Normal'], fontName='Helvetica', fontSize=8,
        textColor=colors.HexColor('#9b2c2c'), leading=11
    )

    story.append(Paragraph(f"Planejamento Personalizado: Alvo {dist_meta} km", title_style))
    story.append(Paragraph("Macrociclo de Treinamento Baseado em Análise Biométrica e Predição de Performance", subtitle_style))
    
    story.append(Paragraph("1. Diagnóstico Biométrico e Ritmos de Treino", section_style))
    dados_biometricos = [
        [Paragraph(f"<b>Peso / Altura:</b> {peso} kg / {altura} m", body_style), Paragraph(f"<b>IMC Calculado:</b> {imc:.1f} ({class_imc})", body_style)],
        [Paragraph(f"<b>Gordura Corporal:</b> {gordura}% ({class_gordura})", body_style), Paragraph(f"<b>Perfil do Corredor:</b> {perfil}", body_style)],
        [Paragraph(f"<b>Pace de Referência:</b> {zonas['Pace Ref']} min/km", body_style), Paragraph(f"<b>Previsão para {dist_meta}k:</b> {zonas['Tempo Previsto Meta']} ({zonas['Pace Meta Medio']} min/km)", body_style)]
    ]
    tabela_bio = Table(dados_biometricos, colWidths=[270, 270])
    tabela_bio.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f7fafc')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#edf2f7')),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(tabela_bio)
    story.append(Spacer(1, 6))
    
    story.append(Paragraph("2. Distribuição Sugerida de Intensidades (Paces)", section_style))
    dados_zonas = [
        [Paragraph("<b>Zona / Tipo de Treino</b>", header_table_style), Paragraph("<b>Descrição do Estímulo</b>", header_table_style), Paragraph("<b>Pace Alvo Ideal</b>", header_table_style)],
        [Paragraph("Z1 - Regenerativo / Leve", body_style), Paragraph("Rodagens fáceis, recuperação ativa e base dos treinos longos.", body_style), Paragraph(f"{formatar_pace(zonas['Z1_Leve'])} min/km", body_style)],
        [Paragraph("Z2 - Ritmo de Prova", body_style), Paragraph("Velocidade específica do objetivo. Desenvolve eficiência metabólica.", body_style), Paragraph(f"{formatar_pace(zonas['Z2_Meta'])} min/km", body_style)],
        [Paragraph("Z3 - Tempo Run (Limiar)", body_style), Paragraph("Corrida contínua firme. Melhora a tolerância ao lactato e fadiga.", body_style), Paragraph(f"{formatar_pace(zonas['Z3_Limiar'])} min/km", body_style)],
        [Paragraph("Z4 - Intervalado / Tiros", body_style), Paragraph("Estímulos curtos de alta intensidade para ganho de VO2 máximo.", body_style), Paragraph(f"{formatar_pace(zonas['Z4_Tiro'])} min/km", body_style)]
    ]
    tabela_zonas = Table(dados_zonas, colWidths=[130, 310, 100])
    tabela_zonas.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2d3748')),
        ('BOTTOMPADDING', (0,0), (-1,0), 5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f7fafc')]),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('PADDING', (0,0), (-1,-1), 4),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(tabela_zonas)
    story.append(Spacer(1, 6))
    
    story.append(Paragraph("3. Cronograma Dinâmico - Primeiras 4 Semanas de Preparação", section_style))
    dados_planilha = [[Paragraph(f"<b>{col}</b>", header_table_style) for col in df_planilha.columns]]
    
    for _, row in df_planilha.iterrows():
        dados_planilha.append([
            Paragraph(str(row['Data']), body_style),
            Paragraph(str(row['Dia da Semana']), body_style),
            Paragraph(str(row['Treino']), body_style),
            Paragraph(str(row['Orientação']), body_style)
        ])
        tabela_treinos = Table(dados_planilha, colWidths=[60, 80, 130, 270], repeatRows=1)
    estilo_treinos = [
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1a202c')),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#e2e8f0')),
        ('PADDING', (0,0), (-1,-1), 4),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]
    
    for idx, row in df_planilha.iterrows():
        i = idx + 1
        if row['Dia da Semana'] == "Segunda":
            estilo_treinos.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#e2e8f0')))
        elif i % 2 == 0:
            estilo_treinos.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')))
            
    tabela_treinos.setStyle(TableStyle(estilo_treinos))
    story.append(tabela_treinos)
    story.append(Spacer(1, 8))
    
    aviso_texto = (f"<b>⚠️ AVISO LEGAL E DE SAÚDE:</b> A preparação física para metas de corrida (especialmente volumes elevados) "
                    "impõe sobrecarga adaptativa aos sistemas cardiovascular e locomotor. É <b>altamente recomendada</b> a realização de "
                    "exames médicos preventivos e o acompanhamento de profissionais de Educação Física para validação presencial desta planilha.")
    tabela_aviso = Table([[Paragraph(aviso_texto, disclaimer_style)]], colWidths=[540])
    tabela_aviso.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#fff5f5')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#fed7d7')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(tabela_aviso)
    
    doc.build(story)

    # ===============================================
    # 5. INTERFACE DO STREAMLIT (WEB APP
    # ===============================================

    st.set_page_config(page_title="Gerador de Planilha Adaptativa", layout="wide")

st.title("🏃‍♂️ Planejamento de Corrida Personalizado e Adaptativo")
st.markdown("Insira seus dados biológicos, seu histórico atual e defina seu **objetivo final** para criar a planilha sob medida.")

# Linha principal para definição da META
st.subheader("🎯 Definição do Objetivo")
col_alvo1, col_alvo2 = st.columns([2, 2])

with col_alvo1:
    distancia_objetivo = st.slider("Qual é a sua distância alvo? (em km)", min_value=1.0, max_value=42.2, value=10.0, step=0.5, help="Escolha de 1 km até a maratona (42.2 km)")
with col_alvo2:
    dist_historico = st.selectbox("Em qual distância você realizou seu tempo de referência recente?", [1.0, 3.0, 5.0, 10.0, 21.1], index=3)

# Duas colunas para dados biométricos e tempos de histórico
col_bio, col_tempo = st.columns(2)

with col_bio:
    st.subheader("📊 Dados Biométricos")
    peso_atleta = st.number_input("Peso (kg)", min_value=40.0, max_value=150.0, value=75.0, step=0.1)
    altura_atleta = st.number_input("Altura (m)", min_value=1.20, max_value=2.30, value=1.75, step=0.01)
    gordura_atleta = st.slider("Percentual de Gordura (%)", min_value=3.0, max_value=50.0, value=18.0, step=0.5)

with col_tempo:
    st.subheader("⏱️ Histórico de Performance")
    tempo_ref_minutos = st.number_input(f"Seu tempo recente nos {dist_historico}k (em minutos)", min_value=3.0, max_value=180.0, value=50.0, step=0.5)

# Executar Cálculos reativos do Streamlit
imc_calc = calcular_imc(peso_atleta, altura_atleta)
perfil_txt, fator_vol = avaliar_perfil(imc_calc, gordura_atleta)

class_imc_txt = "Abaixo do peso" if imc_calc < 18.5 else "Peso normal" if imc_calc < 25 else "Sobrepeso" if imc_calc < 30 else "Obesidade"
class_gordura_txt = "Baixa" if gordura_atleta < 15 else "Moderada/Normal" if gordura_atleta <= 24 else "Alta"

# Cálculos dinâmicos baseados no input adaptável do usuário
zonas_calculadas = calcular_zonas_ritmo_dinamico(tempo_ref_minutos, dist_historico, distancia_objetivo)
df_resultado = gerar_cronograma_treino_dinamico(distancia_objetivo, fator_vol, zonas_calculadas)

# --- Exibição de Resultados na Tela do Navegador ---
st.divider()
st.subheader("📋 Resumo do Diagnóstico e Alvo")

c1, c2, c3, c4 = st.columns(4)
c1.metric("IMC", f"{imc_calc:.1f}", class_imc_txt)
c2.metric("Perfil do Corredor", perfil_txt.split(" / ")[0])
c3.metric("Ritmo Base Informado", f"{zonas_calculadas['Pace Ref']} min/km")
c4.metric(f"Previsão Alvo ({distancia_objetivo}k)", zonas_calculadas['Tempo Previsto Meta'])

# Exibir a planilha interativa no navegador
st.subheader(f"📅 Cronograma de Treinos Progressivos (Foco: {distancia_objetivo} km)")
st.dataframe(df_resultado, use_container_width=True)

# --- Geração e Download do PDF ---
output_pdf = "Planilha_Treino_Corrida_Personalizada.pdf"

exportar_para_pdf(
    output_pdf, peso_atleta, altura_atleta, imc_calc, class_imc_txt, 
    gordura_atleta, class_gordura_txt, perfil_txt, zonas_calculadas, df_resultado, distancia_objetivo
)

with open(output_pdf, "rb") as pdf_file:
    PDFbyte = pdf_file.read()

st.download_button(
    label="📥 Baixar Planilha em PDF Oficial",
    data=PDFbyte,
    file_name=output_pdf,
    mime='application/pdf'
)

# Para rodar o código no navegador:
# streamlit run Untitled6_navegador.app.py