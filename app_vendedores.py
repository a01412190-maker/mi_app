import os
import pandas as pd
import streamlit as st
import altair as alt

# ========================= Configuración de página =========================
st.set_page_config(page_title="Tablero", page_icon="📊", layout="wide")
st.title("📊 Tablero")
st.caption("Tabla filtrable por **REGION**, gráficas (Unidades, Ventas, %) y detalle por vendedor.")

# ========================= Carga de datos directa =========================
@st.cache_data
def load_df():
    """Carga directamente el archivo vendedores.xlsx desde la carpeta."""
    if os.path.exists("vendedores.xlsx"):
        return pd.read_excel("vendedores.xlsx")
    st.error("❌ No se encontró el archivo **vendedores.xlsx** en esta carpeta. "
             "Por favor colócalo junto al archivo app_vendedores.py y vuelve a ejecutar.")
    st.stop()

df_raw = load_df()

# ========================= Normalización de columnas =======================
norm_map = {c.strip().upper(): c for c in df_raw.columns if isinstance(c, str)}

def need(col_key):
    """Devuelve el nombre real de la columna a partir de su clave normalizada."""
    if col_key not in norm_map:
        st.error(f"Falta la columna **{col_key}** en tu archivo. Revisa los encabezados.")
        st.stop()
    return norm_map[col_key]

COL_REGION   = need("REGION")
COL_NOMBRE   = need("NOMBRE")
COL_APELLIDO = need("APELLIDO")
COL_UNIDADES = need("UNIDADES VENDIDAS")
COL_VENTAS   = need("VENTAS TOTALES")
COL_PCT      = norm_map.get("PORCENTAJE DE VENTAS", None)

# ========================= Limpieza / Campos derivados =====================
df = df_raw.copy()
df["VENDEDOR"] = df[COL_NOMBRE].astype(str).str.strip() + " " + df[COL_APELLIDO].astype(str).str.strip()
df["UNIDADES"] = pd.to_numeric(df[COL_UNIDADES], errors="coerce")
df["VENTAS"]   = pd.to_numeric(df[COL_VENTAS], errors="coerce")
if COL_PCT:
    df["PCT_VENTAS"] = pd.to_numeric(df[COL_PCT], errors="coerce")
else:
    total = df["VENTAS"].sum()
    df["PCT_VENTAS"] = (df["VENTAS"] / total * 100).round(2) if total else 0

# ========================= Filtros en sidebar ==============================
with st.sidebar:
    st.header("🔎 Filtros")
    regiones = ["(Todas)"] + sorted(df[COL_REGION].dropna().astype(str).unique().tolist())
    region_sel = st.selectbox("REGION", regiones, index=0)

    base = df if region_sel == "(Todas)" else df[df[COL_REGION].astype(str) == region_sel]
    vendedores_opts = sorted(base["VENDEDOR"].dropna().unique().tolist())
    vendedor_sel = st.selectbox("Vendedor (detalle)", ["(Ninguno)"] + vendedores_opts, index=0)

    if st.button("🔄 Limpiar filtros"):
        st.experimental_rerun()

mask = pd.Series(True, index=df.index)
if region_sel != "(Todas)":
    mask &= df[COL_REGION].astype(str).eq(region_sel)
df_f = df.loc[mask].copy()

# ========================= Métricas rápidas (KPIs) =========================
k1, k2, k3, k4 = st.columns(4)
with k1: st.metric("🧾 Registros (filtro)", len(df_f))
with k2: st.metric("📦 Unidades", int(df_f["UNIDADES"].sum()))
with k3: st.metric("💰 Ventas Totales", f"${df_f['VENTAS'].sum():,.2f}")
with k4:
    pct_global = 0 if df["VENTAS"].sum() == 0 else (df_f["VENTAS"].sum() / df["VENTAS"].sum() * 100)
    st.metric("📊 % del total global", f"{pct_global:.2f}%")

st.divider()

# ========================= Tabla filtrable =====================
st.subheader("📋 Tabla filtrada por REGION")
cols_show = [COL_REGION, "VENDEDOR", "UNIDADES", "VENTAS", "PCT_VENTAS"]
cols_show = [c for c in cols_show if c in df_f.columns]
st.dataframe(df_f[cols_show], use_container_width=True, height=360)
st.download_button("⬇️ Descargar CSV filtrado",
                   data=df_f[cols_show].to_csv(index=False),
                   file_name="vendedores_filtrado.csv",
                   mime="text/csv",
                   use_container_width=True)

st.divider()

# ========================= Gráficas ========================================
tab_u, tab_v, tab_p = st.tabs(["📦 Unidades Vendidas", "💰 Ventas Totales", "📊 % de Ventas"])

def barras(df_plot, x_col, y_col, titulo_y, fmt_tooltip=None):
    """Crea una gráfica de barras Altair."""
    tip = [alt.Tooltip(x_col, title=x_col),
           alt.Tooltip(y_col, title=titulo_y, format=fmt_tooltip or "")]
    return (alt.Chart(df_plot)
            .mark_bar()
            .encode(x=alt.X(x_col, sort='-y'),
                    y=alt.Y(y_col, title=titulo_y),
                    tooltip=tip)
            .properties(height=360))

# ---- Tab Unidades ----
with tab_u:
    c1, c2 = st.columns(2)
    with c1:
        g_reg = df_f.groupby(COL_REGION, dropna=True)["UNIDADES"].sum().reset_index()
        st.markdown("**Por REGION**")
        st.altair_chart(barras(g_reg, COL_REGION, "UNIDADES", "Unidades", ",.0f"), use_container_width=True)
    with c2:
        top_n = st.slider("Top N vendedores (por Unidades)", 5, 30, 10)
        g_v = (df_f.groupby("VENDEDOR")["UNIDADES"].sum().reset_index()
               .sort_values("UNIDADES", ascending=False).head(top_n))
        st.markdown("**Top vendedores**")
        st.altair_chart(barras(g_v, "VENDEDOR", "UNIDADES", "Unidades", ",.0f"), use_container_width=True)

# ---- Tab Ventas ----
with tab_v:
    c1, c2 = st.columns(2)
    with c1:
        g_reg = df_f.groupby(COL_REGION, dropna=True)["VENTAS"].sum().reset_index()
        st.markdown("**Por REGION**")
        st.altair_chart(barras(g_reg, COL_REGION, "VENTAS", "Ventas", "$,.2f"), use_container_width=True)
    with c2:
        top_n = st.slider("Top N vendedores (por Ventas)", 5, 30, 10, key="v")
        g_v = (df_f.groupby("VENDEDOR")["VENTAS"].sum().reset_index()
               .sort_values("VENTAS", ascending=False).head(top_n))
        st.markdown("**Top vendedores**")
        st.altair_chart(barras(g_v, "VENDEDOR", "VENTAS", "Ventas", "$,.2f"), use_container_width=True)

# ---- Tab % Ventas ----
with tab_p:
    c1, c2 = st.columns(2)
    with c1:
        g_reg = df_f.groupby(COL_REGION)["VENTAS"].sum().reset_index()
        total = g_reg["VENTAS"].sum()
        g_reg["PCT_VENTAS"] = (g_reg["VENTAS"] / total * 100).round(2)
        st.markdown("**% de Ventas por REGION**")
        st.altair_chart(barras(g_reg, COL_REGION, "PCT_VENTAS", "% Ventas", ",.2f"), use_container_width=True)
    with c2:
        top_n = st.slider("Top N vendedores (por %)", 5, 30, 10, key="p")
        g_v = df_f.groupby("VENDEDOR")["VENTAS"].sum().reset_index()
        total_v = g_v["VENTAS"].sum()
        g_v["PCT_VENTAS"] = (g_v["VENTAS"] / total_v * 100).round(2)
        g_v = g_v.sort_values("PCT_VENTAS", ascending=False).head(top_n)
        st.markdown("**% de Ventas por Vendedor**")
        st.altair_chart(barras(g_v, "VENDEDOR", "PCT_VENTAS", "% Ventas", ",.2f"), use_container_width=True)

st.divider()

# ========================= Detalle de vendedor =====================
st.subheader("👤 Detalle de Vendedor")
if vendedor_sel == "(Ninguno)":
    st.info("Selecciona un vendedor en la barra lateral para ver su detalle.")
else:
    df_v = df_f[df_f["VENDEDOR"] == vendedor_sel]
    m1, m2, m3 = st.columns(3)
    with m1: st.metric("📦 Unidades (vendedor)", int(df_v["UNIDADES"].sum()))
    with m2: st.metric("💰 Ventas (vendedor)", f"${df_v['VENTAS'].sum():,.2f}")
    with m3:
        subtotal = df_f["VENTAS"].sum()
        pct = 0 if subtotal == 0 else (df_v["VENTAS"].sum() / subtotal * 100)
        st.metric("📊 % dentro del filtro", f"{pct:.2f}%")

    with st.expander("📄 Registros del vendedor"):
        st.dataframe(df_v[cols_show], use_container_width=True, height=260)



