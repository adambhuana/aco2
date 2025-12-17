import streamlit as st
import math
import random
import pandas as pd
import time
import pydeck as pdk

# ==================================================
# STREAMLIT CONFIG
# ==================================================
st.set_page_config(page_title="ACO Rute Bantuan Darurat", layout="wide")
st.title("Optimasi Rute Distribusi Bantuan Darurat (ACO)")
st.caption("Proses iterasi ditampilkan langkah demi langkah")

random.seed(1)

# ==================================================
# SIDEBAR - PARAMETER
# ==================================================
st.sidebar.header("Parameter ACO")
num_ants = st.sidebar.slider("Jumlah Tim Relawan", 1, 20, 5)
iterations = st.sidebar.slider("Jumlah Iterasi", 1, 20, 5)
alpha = st.sidebar.slider("Alpha (pheromone)", 1, 5, 1)
beta = st.sidebar.slider("Beta (jarak)", 1, 5, 2)
rho = st.sidebar.slider("Rho (evaporasi)", 0.1, 0.9, 0.5)
Q = st.sidebar.slider("Q (deposit pheromone)", 10, 200, 100)
delay_time = st.sidebar.slider("Delay visual (detik)", 0.0, 2.0, 0.5)

# ==================================================
# DATA KOORDINAT
# ==================================================
st.subheader("📍 Tabel Lokasi Pos Bantuan")

df = pd.DataFrame({
    "Lokasi": ["Pos Utama", "Korban A", "Korban B", "Korban C", "Korban D"],
    "Latitude": [-6.200000, -6.210000, -6.195000, -6.215000, -6.205000],
    "Longitude": [106.816666, 106.820000, 106.830000, 106.825000, 106.810000]
})

selection = st.dataframe(
    df,
    selection_mode="single-row",
    on_select="rerun",
    use_container_width=True
)

# ==================================================
# ZOOM MAP BASED ON SELECTION
# ==================================================
if selection and selection["selection"]["rows"]:
    idx = selection["selection"]["rows"][0]
    map_lat = df.iloc[idx]["Latitude"]
    map_lon = df.iloc[idx]["Longitude"]
    zoom = 15
else:
    map_lat = df["Latitude"].mean()
    map_lon = df["Longitude"].mean()
    zoom = 12

# ==================================================
# MAP
# ==================================================
st.subheader("🗺️ Peta Lokasi")

st.pydeck_chart(pdk.Deck(
    initial_view_state=pdk.ViewState(
        latitude=map_lat,
        longitude=map_lon,
        zoom=zoom
    ),
    layers=[
        pdk.Layer(
            "ScatterplotLayer",
            data=df,
            get_position='[Longitude, Latitude]',
            get_radius=120,
            get_fill_color=[200, 30, 0],
            pickable=True
        )
    ]
))

# ==================================================
# FUNGSI JARAK (HAVERSINE)
# ==================================================
def haversine(lat1, lon1, lat2, lon2):
    R = 6371
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

cities = {i: (df.iloc[i]["Latitude"], df.iloc[i]["Longitude"]) for i in df.index}

def distance(i, j):
    return haversine(*cities[i], *cities[j])

def route_length(route):
    return sum(distance(route[i], route[i+1]) for i in range(len(route)-1))

# ==================================================
# INIT PHEROMONE
# ==================================================
pheromone = {(i, j): 1.0 for i in cities for j in cities if i != j}

# ==================================================
# OUTPUT PLACEHOLDER
# ==================================================
process_box = st.container()
summary_box = st.container()

# ==================================================
# ACO PROCESS
# ==================================================
if st.button("🚑 Jalankan Optimasi"):
    best_route = None
    best_length = float("inf")
    history = []

    for it in range(1, iterations + 1):
        process_box.markdown(f"## 🔁 Iterasi {it}")
        iteration_routes = []

        for ant in range(1, num_ants + 1):
            current = 0
            unvisited = list(cities.keys())
            unvisited.remove(current)
            route = [current]

            process_box.write(f"🐜 Tim {ant} berangkat dari Pos Utama")
            time.sleep(delay_time)

            while unvisited:
                probs, total = [], 0
                for city in unvisited:
                    tau = pheromone[(current, city)] ** alpha
                    eta = (1 / distance(current, city)) ** beta
                    val = tau * eta
                    probs.append((city, val))
                    total += val

                r = random.random() * total
                cumulative = 0
                for city, val in probs:
                    cumulative += val
                    if cumulative >= r:
                        next_city = city
                        break

                route.append(next_city)
                unvisited.remove(next_city)

                process_box.write(
                    f"➡️ Tim {ant}: {df.iloc[current]['Lokasi']} → {df.iloc[next_city]['Lokasi']}"
                )
                time.sleep(delay_time)
                current = next_city

            route.append(route[0])
            length = route_length(route)
            iteration_routes.append((route, length))

            process_box.success(
                f"✅ Tim {ant} selesai | Jarak: {length:.2f} km"
            )
            time.sleep(delay_time)

            if length < best_length:
                best_length = length
                best_route = route

        # =========================
        # UPDATE PHEROMONE
        # =========================
        for edge in pheromone:
            pheromone[edge] *= (1 - rho)

        for route, length in iteration_routes:
            delta = Q / length
            for i in range(len(route)-1):
                a, b = route[i], route[i+1]
                pheromone[(a, b)] += delta
                pheromone[(b, a)] += delta

        history.append((it, round(best_length, 3)))

        process_box.info(
            f"🏆 Rute terbaik sementara (iterasi {it}): "
            f"{[df.iloc[i]['Lokasi'] for i in best_route]} | "
            f"{best_length:.2f} km"
        )

    # ==================================================
    # RINGKASAN AKHIR
    # ==================================================
    summary_box.markdown("## 📊 Ringkasan Hasil")
    history_df = pd.DataFrame(history, columns=["Iterasi", "Jarak Terbaik (km)"])
    summary_box.dataframe(history_df, use_container_width=True)

    summary_box.success("🎯 Optimasi selesai")
    summary_box.markdown("### 🏁 Rute Terbaik Akhir")
    for i in best_route:
        summary_box.markdown(f"- {df.iloc[i]['Lokasi']}")

    summary_box.markdown(f"### 📏 Total Jarak Minimum: **{best_length:.2f} km**")
