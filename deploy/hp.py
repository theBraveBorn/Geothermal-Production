import os
import tempfile
import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from CBHESystem import CBHESystem

try:
    from CoolProp.CoolProp import PropsSI
except ImportError:
    st.error("CoolProp library not found. Please install it using `pip install CoolProp`.")
    st.stop()

# Page configuration
st.set_page_config(
    page_title="Enhanced Geothermal Production",
    page_icon="🔥",
    layout="wide"
)


# Sidebar Controls
st.sidebar.header("Navigation")
app_mode = st.sidebar.radio(
    "Select Feature",
    [ "Coaxial BHE", "Heat Pump Analysis","System Monitor (Coming Soon)"]
)
st.sidebar.markdown("---")

# CBHE Implementation

if app_mode == "Coaxial BHE":
    st.title("♨️ Coaxial Borehole Heat Exchanger (CBHE) Simulator")
    st.markdown(
        "Design, cost, and dynamically simulate coaxial geothermal deep borehole heat exchangers "
        "using rigorous semi-analytical thermal models and transient line-source superposition."
    )

    tab1, tab2 = st.tabs([
        "📐 Coaxial BHE Design & Costing", 
        "⚡ Dynamic Thermal Simulation & Flow Visualizer"
    ])

    # --------------------------------------------------------------------------
    # TAB 1: DESIGN & COSTING
    # --------------------------------------------------------------------------
    with tab1:
        st.subheader("Borehole & Pipe Geometry Design")
        
        col1, col2, col3 = st.columns([1, 1, 1])

        with col1:
            st.markdown("##### 📏 Borehole Trajectory")
            H_val = st.slider("Borehole Axial Length H (m)", 20.0, 500.0, 100.0, step=10.0)
            D_b_mm = st.number_input("Borehole Diameter Db (mm)", min_value=80.0, max_value=400.0, value=150.0, step=5.0)
            rg_val = (D_b_mm / 1000.0) / 2.0  # m

            alpha_deg = st.slider("Inclination Angle α (deg)", 0.0, 75.0, 0.0, step=5.0)
            beta_deg = st.slider("Azimuth Angle β (deg)", 0.0, 360.0, 45.0, step=15.0)
            mode_choice = "vertical" if alpha_deg == 0.0 else "inclined"

        with col2:
            st.markdown("##### ⭕ Pipe Dimensions (Radii in mm)")
            r1i_mm = st.number_input("Inner Pipe Inner Radius r1i (mm)", 10.0, 80.0, 20.0, step=1.0)
            r1o_mm = st.number_input("Inner Pipe Outer Radius r1o (mm)", 12.0, 90.0, 25.0, step=1.0)
            r2i_mm = st.number_input("Outer Pipe Inner Radius r2i (mm)", 20.0, 150.0, 55.0, step=1.0)
            r2o_mm = st.number_input("Outer Pipe Outer Radius r2o (mm)", 25.0, 180.0, 63.0, step=1.0)

        with col3:
            st.markdown("##### 🏗️ Materials")
            inner_mat = st.selectbox(
                "Inner Pipe Material", 
                ["HDPE (High Density Polyethylene)", "Vacuum Insulated Pipe (VIP)", "PEX", "Stainless Steel"]
            )
            outer_mat = st.selectbox("Outer Pipe Material", ["HDPE Standard", "Steel Casing", "Composite Fiber"])
            grout_mat = st.selectbox("Grout Type", ["Thermally Enhanced Grout (2.0 W/mK)", "Standard Bentonite (0.8 W/mK)", "Graphite Additive Grout (3.0 W/mK)"])

            # Map materials to default conductivities
            kw_c = 0.0007 if "VIP" in inner_mat else (0.46 if "HDPE" in inner_mat else (0.38 if "PEX" in inner_mat else 15)) # [W/mK]
            kw_a = 15 if "Steel" in outer_mat else (0.46 if "Standard" in outer_mat else 0.4)

        # Geometric Integrity Validation
        r1i, r1o = r1i_mm / 1000.0, r1o_mm / 1000.0
        r2i, r2o = r2i_mm / 1000.0, r2o_mm / 1000.0

        geom_valid = True
        err_msg = ""

        if r1i >= r1o:
            geom_valid = False
            err_msg = "Inner pipe inner radius (r1i) must be smaller than inner pipe outer radius (r1o)."
        elif r1o >= r2i:
            geom_valid = False
            err_msg = "Inner pipe outer radius (r1o) must be smaller than outer pipe inner radius (r2i)."
        elif r2i >= r2o:
            geom_valid = False
            err_msg = "Outer pipe inner radius (r2i) must be smaller than outer pipe outer radius (r2o)."
        elif r2o >= rg_val:
            geom_valid = False
            err_msg = f"Outer pipe outer radius (r2o = {r2o_mm}mm) must be smaller than Borehole radius (rg = {rg_val*1000}mm)."

        if not geom_valid:
            st.error(f"❌ Geometry Constraint Error: {err_msg}")
            st.stop()
        else:
            st.success("✅ Geometry validation passed! Concentric clearance verified.")

        st.markdown("---")

        # ----------------------------------------------------------------------
        # CAPEX COST CALCULATOR
        # ----------------------------------------------------------------------
        st.subheader("Itemized CAPEX Estimator")
        
        with st.expander("⚙️ Modify Unit Cost Rates", expanded=False):
            cost_col1, cost_col2, cost_col3, cost_col4 = st.columns(4)
            c_drill = cost_col1.number_input("Drilling (€/m)", 20.0, 500.0, 80.0, step=5.0)
            c_inner = cost_col2.number_input("Inner Pipe (€/m)", 5.0, 300.0, 45.0 if "VIP" in inner_mat else 15.0)
            c_outer = cost_col3.number_input("Outer Pipe (€/m)", 10.0, 400.0, 35.0)
            c_grout = cost_col4.number_input("Grout (€/m)", 5.0, 100.0, 20.0)
            c_mob = st.number_input("Mobilization & Installation Fixed Cost (€)", 0.0, 50000.0, 5000.0, step=500.0)

        cost_drilling = H_val * c_drill
        cost_inner_pipe = H_val * c_inner
        cost_outer_pipe = H_val * c_outer
        cost_grout = H_val * c_grout
        cost_total = cost_drilling + cost_inner_pipe + cost_outer_pipe + cost_grout + c_mob
        cost_per_m = cost_total / H_val

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Vertical Depth", f"{H_val * np.cos(np.radians(alpha_deg)):.1f} m", f"Axial: {H_val:.0f} m")
        m2.metric("Inner / Outer Annulus Ratio", f"{(r1o_mm / r2i_mm):.2f}", f"Clearance: {(r2i_mm - r1o_mm):.1f} mm")
        m3.metric("Total CAPEX", f"€{cost_total:,.2f}")
        m4.metric("Unit Cost per Meter", f"€{cost_per_m:.2f} / m")

        # Visualizations: Donut Chart & Schematics
        vcol1, vcol2 = st.columns([1, 1.2])

        with vcol1:
            st.markdown("##### 📊 CAPEX Cost Breakdown")
            cost_labels = ["Drilling", "Inner Pipe", "Outer Pipe", "Grout Material", "Mob/Installation"]
            cost_values = [cost_drilling, cost_inner_pipe, cost_outer_pipe, cost_grout, c_mob]
            
            fig_donut = go.Figure(data=[go.Pie(
                labels=cost_labels, 
                values=cost_values, 
                hole=0.45,
                marker=dict(colors=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"])
            )])
            fig_donut.update_layout(
                margin=dict(l=10, r=10, t=30, b=10),
                height=320,
                legend=dict(orientation="h", y=-0.1)
            )
            st.plotly_chart(fig_donut, use_container_width=True)

        with vcol2:
            st.markdown("##### 🎯 Concentric Cross-Sectional Schematic")
            fig_cross = go.Figure()

            # Circles representing layers
            radii = [r1i_mm, r1o_mm, r2i_mm, r2o_mm, rg_val * 1000.0]
            names = ["Inner Fluid Core", "Inner Pipe Wall", "Annulus Fluid", "Outer Pipe Wall", "Grout Layer"]
            colors = ["#70d6ff", "#ff70a6", "#ff9770", "#ffd670", "#e9d8a6"]

            theta = np.linspace(0, 2*np.pi, 100)

            # Draw outer ground boundary background
            r_ground = rg_val * 1000.0 * 1.3
            fig_cross.add_trace(go.Scatter(
                x=r_ground * np.cos(theta), y=r_ground * np.sin(theta),
                fill="toself", fillcolor="#d8f3dc", line=dict(color="#2dc653", width=1),
                name="Surrounding Rock/Ground", hoverinfo="name"
            ))

            for r, name, col in zip(reversed(radii), reversed(names), reversed(colors)):
                fig_cross.add_trace(go.Scatter(
                    x=r * np.cos(theta), y=r * np.sin(theta),
                    fill="toself", fillcolor=col, line=dict(color="#333333", width=1.5),
                    name=f"{name} ({r:.1f} mm)", hoverinfo="name+text", text=[f"Radius: {r:.1f} mm"]*100
                ))

            fig_cross.update_layout(
                xaxis=dict(visible=False, scaleanchor="y", scaleratio=1),
                yaxis=dict(visible=False),
                margin=dict(l=10, r=10, t=10, b=10),
                height=320,
                showlegend=True,
                legend=dict(font=dict(size=10))
            )
            st.plotly_chart(fig_cross, use_container_width=True)

    # --------------------------------------------------------------------------
    # TAB 2: DYNAMIC THERMAL SIMULATION
    # --------------------------------------------------------------------------
    with tab2:
        st.subheader("⚙️ Operational & Ground Parameters")

        pcol1, pcol2, pcol3 = st.columns(3)

        with pcol1:
            st.markdown("##### ⏱️ Temporal Setup")
            sim_hours = st.slider("Simulation Duration (Hours)", 1, 48, 6, step=1)
            dt_mins = st.selectbox("Time Step dt", [10, 15, 30, 60], index=3)
            N_nodes = st.slider("Discretization Nodes N", 10, 100, 30, step=10)

        with pcol2:
            st.markdown("##### 💧 Hydraulic Parameters")
            flow_lmin = st.number_input("Fluid Flow Rate (L/min)", 5.0, 200.0, 30.0, step=5.0)
            w_m3s = (flow_lmin / 1000.0) / 60.0  # m³/s
            cw_val = 4.19e6  # J/m³K (Water)

            flow_mode = st.radio(
                "Flow Direction Mode", 
                ["Direct Coaxial (Down Center, Up Annulus)", "Reverse Coaxial (Down Annulus, Up Center)"]
            )
            delta_val = 0 if "Direct" in flow_mode else 1

        with pcol3:
            st.markdown("##### 🌡️ Thermal Environment")
            T_in_val = st.number_input("Inlet Temperature Tin (°C)", -5.0, 40.0, 10.0, step=1.0)
            T_surf_val = st.number_input("Surface Temperature Tsurf (°C)", -10.0, 30.0, 12.0, step=1.0)
            grad_T_val = st.number_input("Geothermal Gradient (°C/m)", 0.01, 0.10, 0.035, step=0.005)
            k_s_val = st.number_input("Soil Thermal Conductivity ks (W/m·K)", 1.0, 5.0, 2.8, step=0.1)

        st.markdown("---")

        # Session State Initialization for Transient Results
        if "sim_run_completed" not in st.session_state:
            st.session_state.sim_run_completed = False

        if st.button("▶️ Run Transient Simulation", type="primary", use_container_width=True):
            dt_sec = dt_mins * 60
            total_steps = int((sim_hours * 3600) / dt_sec)

            # Construct parameter dictionary directly from UI
            sim_params = {
                'H': H_val,
                'N': N_nodes,
				'dci': 2 * r1i, 
                'dco': 2 * r1o,
                'dai': 2 * r2i,
                'dao': 2 * r2o,
                'db': D_b_mm / 1000.0,
                'alpha': alpha_deg,
                'beta': beta_deg,
                'x0': 0.0,
                'y0': 0.0,
                'rg': rg_val,
                'w': w_m3s,
                'cw': cw_val,
                'T_in': T_in_val,
                'T_rs': T_surf_val,
                'T_surface': T_surf_val,
                'T_infinity': T_surf_val + grad_T_val * 2 * (H_val * np.cos(np.radians(alpha_deg))),
                'grad_T': grad_T_val,
				'kwp_a': kw_a,
                'kwp_c': kw_c,
                'R_s': 0.01,
                'alpha_s': 1.406e-6,
                'k_s': k_s_val,
                'delta': delta_val
            }

            system = CBHESystem(sim_params, mode=mode_choice)
            
            progress_bar = st.progress(0.0)
            status_text = st.empty()

            history_time = []
            history_Tout = []
            history_Q = []
            history_Tb_avg = []
            profile_snapshots = []

            for step in range(1, total_steps + 1):
                current_time_sec = step * dt_sec
                current_hr = current_time_sec / 3600.0

                T_out, T_b_prof, z_fl, Tf1, Tf2 = system.execute_time_step(dt_sec, current_time_sec)
                
                # Calculate Heat Extraction Rate (kW)
                # Q = w * cw * (Tout - Tin) / 1000
                Q_kW = (w_m3s * cw_val * (T_out - T_in_val)) / 1000.0

                history_time.append(current_hr)
                history_Tout.append(T_out)
                history_Q.append(Q_kW)
                history_Tb_avg.append(np.mean(T_b_prof))

                profile_snapshots.append({
                    'hour': current_hr,
                    'z': z_fl.copy(),
                    'Tf1': Tf1.copy(),
                    'Tf2': Tf2.copy(),
                    'Tb': T_b_prof.copy(),
                    'z_nodes': system.z_nodes.copy()
                })

                frac = step / total_steps
                progress_bar.progress(frac)
                status_text.text(f"Simulating Time Step {step}/{total_steps} (Hour {current_hr:.2f}) - Tout = {T_out:.2f} °C")

            status_text.success("🎉 Simulation Completed Successfully!")

            # Store in Session State
            st.session_state.sim_results = {
                'time': history_time,
                'Tout': history_Tout,
                'Q_kW': history_Q,
                'Tb_avg': history_Tb_avg,
                'snapshots': profile_snapshots,
                'params': sim_params
            }
            st.session_state.sim_run_completed = True

        # Render Simulation Results
        if st.session_state.sim_run_completed:
            res = st.session_state.sim_results
            
            st.markdown("### 📈 Transient Performance KPIs")
            kpi1, kpi2, kpi3, kpi4 = st.columns(4)

            last_Tout = res['Tout'][-1]
            last_Q = res['Q_kW'][-1]
            cum_energy_kWh = np.trapezoid(res['Q_kW'], res['time'])
            last_Tb = res['Tb_avg'][-1]

            kpi1.metric("Final Outlet Temp (Tout)", f"{last_Tout:.2f} °C", f"{last_Tout - T_in_val:+.2f} °C ΔT")
            kpi2.metric("Heat Rate (Q)", f"{last_Q:.2f} kW", "Extraction" if last_Q > 0 else "Injection")
            kpi3.metric("Cumulative Energy", f"{cum_energy_kWh:.2f} kWh")
            kpi4.metric("Avg Borehole Wall Temp", f"{last_Tb:.2f} °C")

            st.markdown("---")

            # ------------------------------------------------------------------
            # VISUALIZER: ANIMATED / SLIDER PROFILES & TIME-SERIES
            # ------------------------------------------------------------------
            vtab1, vtab2 = st.columns([1.1, 0.9])

            with vtab1:
                st.markdown("##### 🌡️ Depth vs. Temperature Profiles")
                snapshots = res['snapshots']
                max_snap_idx = len(snapshots) - 1

                selected_idx = st.slider("Select Simulation Snapshot (Hour)", 0, max_snap_idx, max_snap_idx, format="Step %d")
                snap = snapshots[selected_idx]

                depth_scale = np.cos(np.radians(alpha_deg))
                z_vert = snap['z'] * depth_scale
                z_nodes_vert = snap['z_nodes'] * depth_scale

                fig_prof = go.Figure()

                # Determine Pipe Labels according to delta
                if delta_val == 0:
                    lbl_pipe1 = "Pipe 1 (Center Pipe, Downward ⬇️)"
                    lbl_pipe2 = "Pipe 2 (Annulus Space, Upward ⬆️)"
                else:
                    lbl_pipe1 = "Pipe 1 (Center Pipe, Upward ⬆️)"
                    lbl_pipe2 = "Pipe 2 (Annulus Space, Downward ⬇️)"

                # Fluid Profiles
                fig_prof.add_trace(go.Scatter(
                    x=snap['Tf1'], y=-z_vert, mode='lines',
                    name=lbl_pipe1, line=dict(color='red', width=3)
                ))
                fig_prof.add_trace(go.Scatter(
                    x=snap['Tf2'], y=-z_vert, mode='lines',
                    name=lbl_pipe2, line=dict(color='blue', width=3, dash='dash')
                ))

                # Borehole Wall Temperature Profile
                borehole_plot = False
                if borehole_plot:
                    fig_prof.add_trace(go.Scatter(
                        x=snap['Tb'], y=-z_nodes_vert, mode='lines+markers',
                        name="Borehole Wall (Tb)", line=dict(color='black', width=2)
                    ))

                fig_prof.update_layout(
                    title=f"Temperature Profiles at Hour {snap['hour']:.2f}",
                    xaxis=dict(title="Temperature (°C)", side='top'),
                    yaxis=dict(title="Vertical Depth (m)"),
                    height=450,
                    margin=dict(l=10, r=10, t=50, b=10),
                    legend=dict(orientation="h", y=-0.15)
                )
                st.plotly_chart(fig_prof, use_container_width=True)

            with vtab2:
                st.markdown("##### ⏳ Transient Performance History")
                
                fig_hist = make_subplots(specs=[[{"secondary_y": True}]])

                fig_hist.add_trace(
                    go.Scatter(x=res['time'], y=res['Tout'], name="Outlet Temp Tout (°C)", line=dict(color="crimson", width=2.5)),
                    secondary_y=False
                )
                fig_hist.add_trace(
                    go.Scatter(x=res['time'], y=res['Q_kW'], name="Heat Rate Q (kW)", line=dict(color="teal", width=2, dash='dot')),
                    secondary_y=True
                )

                fig_hist.update_xaxes(title_text="Time (Hours)")
                fig_hist.update_yaxes(title_text="Outlet Temp (°C)", secondary_y=False)
                fig_hist.update_yaxes(title_text="Heat Rate (kW)", secondary_y=True)

                fig_hist.update_layout(
                    title="Outlet Temperature & Heat Extraction Rate",
                    height=450,
                    margin=dict(l=10, r=10, t=50, b=10),
                    legend=dict(orientation="h", y=-0.2)
                )
                st.plotly_chart(fig_hist, use_container_width=True)


elif app_mode == "Heat Pump Analysis":
    st.sidebar.header("Heat Pump Architecture")
    hp_arch = st.sidebar.radio(
        "Select Heat Pump Model",
        [
            "Heat Pump P-h chart Analysis",
            "Simple Heat Pump (Simulation)",
            "Two-Stage Heat Pump (Simulation)"
        ],
        index=0
    )
    st.sidebar.markdown("---")

    def build_ph_dome(fluid_code):
        t_crit_k = PropsSI('Tcrit', fluid_code)
        p_crit_bar = PropsSI('Pcrit', fluid_code) / 1e5
        h_crit_kj = PropsSI('H', 'P', p_crit_bar * 1e5, 'Q', 0, fluid_code) / 1000.0
        t_min_k = PropsSI('Tmin', fluid_code)

        t_sat_range = np.linspace(max(t_min_k + 1.0, 220.0), t_crit_k - 0.05, 200)
        h_liq, h_vap, p_sat = [], [], []

        for t_sat in t_sat_range:
            try:
                p_sat.append(PropsSI('P', 'T', t_sat, 'Q', 0, fluid_code) / 1e5)
                h_liq.append(PropsSI('H', 'T', t_sat, 'Q', 0, fluid_code) / 1000.0)
                h_vap.append(PropsSI('H', 'T', t_sat, 'Q', 1, fluid_code) / 1000.0)
            except Exception:
                pass

        h_liq.append(h_crit_kj)
        h_vap.append(h_crit_kj)
        p_sat_all = p_sat + [p_crit_bar]
        return h_liq, h_vap, p_sat_all

    # --------------------------------------------------------------------------
    # OPTION 1: SIMPLE TESPY HEAT PUMP WITH CBHE COUPLING
    # (Evaporator -> Compressor -> Condenser -> Expansion Valve)
    # --------------------------------------------------------------------------
    if hp_arch == "Simple Heat Pump (Simulation)":
        st.title("🔄 Simple TESPy Heat Pump + Coaxial BHE Analysis")
        st.markdown(
            "Closed single-stage **TESPy** heat pump loop (**Evaporator → Compressor → Condenser → Expansion Valve**) "
            "coupled with the Coaxial Borehole Heat Exchanger (`CBHE`)."
        )

        try:
            from tespy.networks import Network
            from tespy.connections import Connection
            from tespy.components import (
                Compressor, Valve, HeatExchanger, Source, Sink, CycleCloser
            )
        except ImportError:
            st.error("TESPy library not found. Please install it using `pip install tespy`.")
            st.stop()

        SIMPLE_TESPY_REFS = {
            "Carbon Dioxide (R744)": "R744",
            "Propane (R290)": "R290",
            "Ammonia (R717)": "NH3",
            "Tetrafluoroethane (R134a)": "R134a",
            "Difluoromethane (R32)": "R32",
            "2,3,3,3-Tetrafluoropropene (R1234yf)": "R1234yf"
        }

        ref_label = st.sidebar.selectbox("Select Refrigerant", list(SIMPLE_TESPY_REFS.keys()), index=0)
        ref_code = SIMPLE_TESPY_REFS[ref_label]

        t_crit_c = PropsSI('Tcrit', ref_code) - 273.15
        p_crit_bar = PropsSI('Pcrit', ref_code) / 1e5
        st.sidebar.markdown(f"**Critical Point:** {t_crit_c:.2f} °C | {p_crit_bar:.2f} bar")
        st.sidebar.markdown("---")

        # CBHE Heat Source Coupling
        st.sidebar.header("1. CBHE Heat Source Loop")
        use_cbhe_simple = False
        bhe_q_avail = None

        if st.session_state.get("sim_run_completed"):
            use_cbhe_simple = st.sidebar.checkbox("Couple with Transient CBHE Results", value=True, key="cbhe_simple_tespy")

        if use_cbhe_simple:
            res = st.session_state.sim_results
            t_src_in = float(res['Tout'][-1])
            bhe_q_avail = float(res['Q_kW'][-1])
            st.sidebar.success(
                f"**CBHE Coupled:**\n"
                f"- BHE Outlet (Source In): {t_src_in:.2f} °C\n"
                f"- Available BHE Heat: {bhe_q_avail:.2f} kW"
            )
        else:
            t_src_in = st.sidebar.slider("BHE / Source Inlet Temp (°C)", 2.0, 40.0, 12.0, 0.5)

        t_src_out = st.sidebar.slider(
            "BHE / Source Outlet Temp (°C)",
            min_value=-5.0,
            max_value=float(t_src_in - 1.0),
            value=min(7.0, float(t_src_in - 2.0)),
            step=0.5
        )

        # Condenser / Heat Sink Parameters
        st.sidebar.header("2. Condenser & Compressor")
        max_cond_c = min(80.0, float(np.floor(t_crit_c - 1.0)))
        t_cond_c = st.sidebar.slider("Condensing Dew Temp (°C)", 25.0, max_cond_c, min(50.0, max_cond_c - 5.0), 0.5)
        t_sink_in = st.sidebar.slider("Sink Return Temp (°C)", 15.0, 70.0, 35.0, 1.0)
        t_sink_out = st.sidebar.slider("Sink Supply Temp (°C)", 25.0, 85.0, 45.0, 1.0)

        if t_sink_out <= t_sink_in:
            st.sidebar.error("Sink Supply Temp must be higher than Sink Return Temp!")
            st.stop()

        q_cond_target_kw = st.sidebar.number_input("Target Condenser Heat (kW)", 1.0, 1000.0, 20.0, 1.0)
        eta_comp = st.sidebar.slider("Compressor Isentropic Efficiency (%)", 55, 95, 78, 1) / 100.0
        dt_sh = st.sidebar.slider("Evaporator Superheat ΔT (K)", 0.0, 15.0, 4.0, 0.5)
        dt_sc = st.sidebar.slider("Condenser Subcooling ΔT (K)", 0.0, 15.0, 3.0, 0.5)

        @st.cache_data(show_spinner=True)
        def run_simple_tespy_hp(
            fluid, t_s_in, t_s_out, t_cd_dew, t_snk_in, t_snk_out,
            q_cond_kw, eta_s, sh_k, sc_k
        ):
            nw = Network()
            nw.units.set_defaults(
                temperature="degC", pressure="bar", enthalpy="kJ/kg",
                power="kW", heat="kW", pressure_difference="bar"
            )

            # Main refrigerant loop: Evaporator -> Compressor -> Condenser -> Expansion Valve
            cc = CycleCloser("cycle closer")
            evap = HeatExchanger("evaporator")
            comp = Compressor("compressor")
            cond = HeatExchanger("condenser")
            valve = Valve("expansion valve")

            # Heat source (CBHE) and heat sink streams
            src_in = Source("cbhe source in")
            src_out = Sink("cbhe source out")
            snk_in = Source("heat sink in")
            snk_out = Sink("heat sink out")

            # Refrigerant connections:
            # c0: CycleCloser -> Evaporator (low-pressure two-phase refrigerant in)
            # c1: Evaporator -> Compressor (low-pressure vapor out)
            # c2: Compressor -> Condenser (high-pressure hot vapor out)
            # c3: Condenser -> Expansion Valve (high-pressure subcooled/sat liquid out)
            # c4: Expansion Valve -> CycleCloser (throttled refrigerant out)
            c0 = Connection(cc, "out1", evap, "in2", label="0")
            c1 = Connection(evap, "out2", comp, "in1", label="1")
            c2 = Connection(comp, "out1", cond, "in1", label="2")
            c3 = Connection(cond, "out1", valve, "in1", label="3")
            c4 = Connection(valve, "out1", cc, "in1", label="4")

            # Secondary water loops
            cs1 = Connection(src_in, "out1", evap, "in1", label="s1")
            cs2 = Connection(evap, "out1", src_out, "in1", label="s2")

            cw1 = Connection(snk_in, "out1", cond, "in2", label="w1")
            cw2 = Connection(cond, "out2", snk_out, "in1", label="w2")

            nw.add_conns(c0, c1, c2, c3, c4, cs1, cs2, cw1, cw2)

            # Component specifications
            evap.set_attr(pr1=0.99, pr2=0.99)
            cond.set_attr(pr1=0.99, pr2=0.99, Q=-abs(q_cond_kw))
            comp.set_attr(eta_s=eta_s)

            # Connection specifications
            c0.set_attr(fluid={fluid: 1.0})
            c1.set_attr(td_dew=sh_k)
            c3.set_attr(T=t_cd_dew - sc_k)

            # Evaporation pressure derived from saturation at t_s_out - 4 K
            t_evap_sat = t_s_out - 4.0
            p_evap_bar = PropsSI('P', 'T', t_evap_sat + 273.15, 'Q', 1, fluid) / 1e5
            p_cond_bar = PropsSI('P', 'T', t_cd_dew + 273.15, 'Q', 0, fluid) / 1e5

            c1.set_attr(p=p_evap_bar)
            c3.set_attr(p=p_cond_bar)

            cs1.set_attr(T=t_s_in, p=2.0, fluid={"water": 1.0})
            cs2.set_attr(T=t_s_out)

            cw1.set_attr(T=t_snk_in, p=2.0, fluid={"water": 1.0})
            cw2.set_attr(T=t_snk_out)

            nw.solve("design")

            q_cond_val = abs(cond.Q.val)
            q_evap_val = abs(evap.Q.val)
            w_comp_val = comp.P.val
            cop_val = q_cond_val / w_comp_val

            rows = []
            for conn in nw.conns["object"]:
                fl_name = max(conn.fluid.val, key=conn.fluid.val.get)
                rows.append({
                    "Conn": conn.label,
                    "Path": f"{conn.source.label} → {conn.target.label}",
                    "Fluid": fl_name,
                    "Mass Flow (kg/s)": conn.m.val,
                    "Pressure (bar)": conn.p.val,
                    "Temp (°C)": conn.T.val,
                    "Enthalpy (kJ/kg)": conn.h.val,
                    "Vapor Quality (x)": conn.x.val if conn.x.val is not None else np.nan
                })

            loop_conns = {"0": c0, "1": c1, "2": c2, "3": c3, "4": c4}
            ph_order = ["1", "2", "3", "4", "1"]

            return {
                "cop": cop_val,
                "w_comp_kw": w_comp_val,
                "q_cond_kw": q_cond_val,
                "q_evap_kw": q_evap_val,
                "m_ref_kgs": c1.m.val,
                "m_src_kgs": cs1.m.val,
                "df_streams": pd.DataFrame(rows),
                "ph_h": [loop_conns[k].h.val for k in ph_order],
                "ph_p": [loop_conns[k].p.val for k in ph_order],
                "ph_labels": ["1 (Comp In)", "2 (Cond In)", "3 (Valve In)", "4 (Evap In)", ""]
            }

        with st.spinner("Solving simple TESPy heat pump network..."):
            try:
                sim_hp = run_simple_tespy_hp(
                    ref_code, t_src_in, t_src_out, t_cond_c, t_sink_in, t_sink_out,
                    q_cond_target_kw, eta_comp, dt_sh, dt_sc
                )
            except Exception as exc:
                st.error(f"❌ TESPy Solver Error: {exc}")
                st.info("Adjust source/sink temperatures or superheat/subcooling so heat transfer remains physically feasible.")
                st.stop()

        if use_cbhe_simple and bhe_q_avail is not None and sim_hp["q_evap_kw"] > bhe_q_avail:
            st.warning(
                f"⚠️ **CBHE Heat Deficit:** Evaporator requires **{sim_hp['q_evap_kw']:.2f} kW**, "
                f"exceeding the latest CBHE extraction rate of **{bhe_q_avail:.2f} kW**."
            )

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Heating COP", f"{sim_hp['cop']:.2f}")
        k2.metric("Compressor Power", f"{sim_hp['w_comp_kw']:.2f} kW")
        k3.metric("Condenser Heat", f"{sim_hp['q_cond_kw']:.2f} kW")
        k4.metric("Evaporator Heat", f"{sim_hp['q_evap_kw']:.2f} kW")

        st.markdown("---")
        t1, t2, t3 = st.tabs(["📉 P-h Cycle Diagram", "📊 Sensitivity Sweep", "🧮 TESPy Stream Table"])

        with t1:
            h_liq, h_vap, p_sat_all = build_ph_dome(ref_code)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=h_liq, y=p_sat_all, mode="lines", name="Saturated Liquid", line=dict(color="blue", width=2)))
            fig.add_trace(go.Scatter(x=h_vap, y=p_sat_all, mode="lines", name="Saturated Vapor", line=dict(color="red", width=2)))
            fig.add_trace(go.Scatter(
                x=sim_hp["ph_h"], y=sim_hp["ph_p"],
                mode="lines+markers+text",
                name="Simple TESPy Loop",
                text=sim_hp["ph_labels"],
                textposition="top right",
                line=dict(color="black", width=3),
                marker=dict(size=8, color="black")
            ))
            fig.update_layout(
                title=f"Simple TESPy Heat Pump P-h Diagram — {ref_label}",
                xaxis_title="Enthalpy h (kJ/kg)",
                yaxis_title="Pressure P (bar)",
                yaxis_type="log",
                height=580
            )
            st.plotly_chart(fig, use_container_width=True)

        with t2:
            sweep_choice = st.selectbox(
                "Vary Parameter",
                ["BHE / Source Inlet Temp (°C)", "Condensing Dew Temp (°C)", "Compressor Isentropic Efficiency (%)"]
            )
            xs, cops_out = [], []

            if sweep_choice == "BHE / Source Inlet Temp (°C)":
                for val in np.linspace(max(t_src_out + 2.0, 5.0), 30.0, 8):
                    try:
                        r = run_simple_tespy_hp(
                            ref_code, float(val), t_src_out, t_cond_c, t_sink_in, t_sink_out,
                            q_cond_target_kw, eta_comp, dt_sh, dt_sc
                        )
                        xs.append(val)
                        cops_out.append(r["cop"])
                    except Exception:
                        pass
            elif sweep_choice == "Condensing Dew Temp (°C)":
                for val in np.linspace(max(t_sink_out + 2.0, 35.0), max_cond_c, 8):
                    try:
                        r = run_simple_tespy_hp(
                            ref_code, t_src_in, t_src_out, float(val), t_sink_in, t_sink_out,
                            q_cond_target_kw, eta_comp, dt_sh, dt_sc
                        )
                        xs.append(val)
                        cops_out.append(r["cop"])
                    except Exception:
                        pass
            else:
                for val in np.linspace(60.0, 90.0, 8):
                    try:
                        r = run_simple_tespy_hp(
                            ref_code, t_src_in, t_src_out, t_cond_c, t_sink_in, t_sink_out,
                            q_cond_target_kw, float(val) / 100.0, dt_sh, dt_sc
                        )
                        xs.append(val)
                        cops_out.append(r["cop"])
                    except Exception:
                        pass

            fig_sw = go.Figure()
            fig_sw.add_trace(go.Scatter(x=xs, y=cops_out, mode="lines+markers", name="COP", line=dict(color="firebrick", width=3)))
            fig_sw.update_layout(title=f"COP Sensitivity vs. {sweep_choice}", xaxis_title=sweep_choice, yaxis_title="Heating COP", height=450)
            st.plotly_chart(fig_sw, use_container_width=True)

        with t3:
            st.subheader("TESPy Network Connections")
            st.dataframe(
                sim_hp["df_streams"].style.format({
                    "Mass Flow (kg/s)": "{:.4f}",
                    "Pressure (bar)": "{:.2f}",
                    "Temp (°C)": "{:.2f}",
                    "Enthalpy (kJ/kg)": "{:.2f}",
                    "Vapor Quality (x)": "{:.3f}"
                }),
                use_container_width=True
            )

    # --------------------------------------------------------------------------
    # OPTION 2: "Heat Pump P-h chart Analysis"
    # --------------------------------------------------------------------------
    elif hp_arch == "Heat Pump P-h chart Analysis":
        st.title("Heat Pump Cycle & Coaxial Borehole Heat Exchanger Analysis")
        st.markdown("Interactively analyze heat pump cycles with a Coaxial BHE")

        REFRIGERANT_NAMES = {
            "Tetrafluoroethane (HFC-134a)": "R134a",
            "Blend of R-32 and R-125 (50%/50%)": "R410A",
            "Difluoromethane (HFC-32)": "R32",
            "Propane": "R290",
            "2,3,3,3-Tetrafluoropropene": "R1234yf",
            "Ammonia": "R717",
            "Carbon Dioxide": "R744"
        }

        refrigerant_label = st.sidebar.selectbox(
            "Select Refrigerant",
            ["Carbon Dioxide", "Ammonia", "Blend of R-32 and R-125 (50%/50%)", "Difluoromethane (HFC-32)",
             "Propane", "2,3,3,3-Tetrafluoropropene"],
            index=0
        )
        refrigerant = REFRIGERANT_NAMES[refrigerant_label]

        T_crit_C = PropsSI('Tcrit', refrigerant) - 273.15
        P_crit_bar = PropsSI('Pcrit', refrigerant) / 1e5
        st.sidebar.markdown(f"**Critical Point:** {T_crit_C:.2f} °C | {P_crit_bar:.2f} bar")

        is_transcritical = st.sidebar.checkbox("Enable Transcritical Analysis")
        if is_transcritical:
            st.sidebar.info("Gas Cooling enabled, please input Compressor discharge state")
            t_gc_in = st.sidebar.slider(
                "Compressor Discharge Temperature (°C)",
                min_value=round(T_crit_C) + 0.0,
                max_value=round(T_crit_C) + 50.0,
                value=T_crit_C + 25.0,
                step=0.1
            )
            p_gc = st.sidebar.slider(
                "Compressor Discharge Pressure (bar)",
                min_value=round(P_crit_bar) + 0.0,
                max_value=round(P_crit_bar) + 50.0,
                value=P_crit_bar + 10.0,
                step=0.1
            )
        else:
            t_gc_in = None
            p_gc = None

        max_slider_cond = min(75.0, float(np.floor(T_crit_C - 0.5)))
        default_cond = min(45.0, max_slider_cond - 2.0)

        t_cond_c = st.sidebar.slider(
            "Condensing Temperature (°C)" if not is_transcritical else "Gas Cooler Outlet Temperature (°C)",
            min_value=-10.0,
            max_value=round(T_crit_C) - 0.5 if not is_transcritical else round(T_crit_C) + 50.0,
            value=max(10.0, default_cond),
            step=0.1
        )

        if is_transcritical:
            st.sidebar.markdown("---")

        use_cbhe_data = False
        if st.session_state.get("sim_run_completed"):
            st.sidebar.markdown("### BHE Integration")
            use_cbhe_data = st.sidebar.checkbox("Use Transient CBHE Results", value=True, key="cbhe_prior")

        if use_cbhe_data:
            res = st.session_state.sim_results
            last_T_out = res['Tout'][-1]
            last_Q_evap = res['Q_kW'][-1]
            pinch_dt = st.sidebar.slider("Evaporator Approach Temp ΔT (K)", 0.0, 20.0, 16.0, 0.5)
            t_evap_c = last_T_out - pinch_dt
            st.sidebar.success(
                f"**BHE Input Active:**\n"
                f"- BHE Outlet: {last_T_out:.2f} °C\n"
                f"- Evaporating at: {t_evap_c:.2f} °C\n"
                f"- Source Heat Available: {last_Q_evap:.2f} kW"
            )
        else:
            t_evap_c = st.sidebar.slider("Evaporating Temperature (°C)", -30.0, 20.0, -5.0, 0.1)
            heating_capacity_kw = st.sidebar.number_input("Heating Demand / Capacity (kW)", value=10.0, step=0.1)

        if t_evap_c >= t_cond_c:
            st.sidebar.error("Evaporating temperature must be lower than Condensing temperature!")
            st.stop()

        superheat_k = st.sidebar.slider("Superheating (K)", 0.0, 20.0, 0.0, 0.1)
        subcooling_k = st.sidebar.slider("Subcooling (K)", 0.0, 15.0, 0.0, 0.1)
        st.sidebar.markdown("---")
        eta_is = st.sidebar.slider("Compressor Isentropic Efficiency (%)", 50, 100, 75, 1) / 100.0
        st.sidebar.markdown("---")
        st.sidebar.header("2. Sensitivity Analysis Mode")
        sens_var = st.sidebar.selectbox(
            "Vary Parameter for Sensitivity Chart",
            ["Evaporating Temperature", "Condensing Temperature", "Compressor Efficiency", "Superheating"]
        )

        def get_cycle_points(ref, t_evap, t_cond, sh, sc, eff_is, trans=is_transcritical, p_gc_val=p_gc, t_gc_val=t_gc_in):
            T_evap_K = t_evap + 273.15
            T_cond_K = t_cond + 273.15

            P_evap = PropsSI('P', 'T', T_evap_K, 'Q', 1, ref)
            T1_K = T_evap_K + sh

            if sh < 1e-4:
                h1 = PropsSI('H', 'P', P_evap, 'Q', 1, ref)
                s1 = PropsSI('S', 'P', P_evap, 'Q', 1, ref)
            else:
                h1 = PropsSI('H', 'P', P_evap, 'T', T1_K, ref)
                s1 = PropsSI('S', 'P', P_evap, 'T', T1_K, ref)

            if trans:
                P_cond = p_gc_val * 1e5
                T3_K = T_cond_K - sc
                h3 = PropsSI('H', 'P', P_cond, 'T', T3_K, ref)
            else:
                P_cond = PropsSI('P', 'T', T_cond_K, 'Q', 0, ref)
                T3_K = T_cond_K - sc
                if sc < 1e-4:
                    h3 = PropsSI('H', 'P', P_cond, 'Q', 0, ref)
                else:
                    h3 = PropsSI('H', 'P', P_cond, 'T', T3_K, ref)

            h2s = PropsSI('H', 'P', P_cond, 'S', s1, ref)
            h2 = h1 + (h2s - h1) / eff_is
            h4 = h3

            return {
                'P_evap_bar': P_evap / 1e5,
                'P_cond_bar': P_cond / 1e5,
                'h1_kj': h1 / 1000,
                'h2_kj': h2 / 1000,
                'h3_kj': h3 / 1000,
                'h4_kj': h4 / 1000,
                'q_cond_kj': (h2 - h3) / 1000,
                'q_evap_kj': (h1 - h4) / 1000,
                'w_comp_kj': (h2 - h1) / 1000,
            }

        cycle = get_cycle_points(refrigerant, t_evap_c, t_cond_c, superheat_k, subcooling_k, eta_is)

        if use_cbhe_data:
            mass_flow_rate = last_Q_evap / cycle['q_evap_kj']
            compressor_power_kw = mass_flow_rate * cycle['w_comp_kj']
            heating_capacity_kw = mass_flow_rate * cycle['q_cond_kj']
        else:
            mass_flow_rate = heating_capacity_kw / cycle['q_cond_kj']
            compressor_power_kw = mass_flow_rate * cycle['w_comp_kj']
            last_Q_evap = mass_flow_rate * cycle['q_evap_kj']

        cop_heating = cycle['q_cond_kj'] / cycle['w_comp_kj']
        cop_threshold = 10.0

        help_text = (
            "⚠️ **High COP Detected:** The pressure ratio (lift) is very small, "
            "resulting in low compressor work. Verify your evaporator and "
            "discharge pressure inputs."
            if cop_heating > cop_threshold
            else "Standard calculated Coefficient of Performance for heating."
        )
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Heating COP", f"{cop_heating:.2f}", help=help_text)
        col2.metric("Compressor Power", f"{compressor_power_kw:.2f} kW")
        col3.metric("Mass Flow Rate", f"{mass_flow_rate * 3600:.1f} kg/h")
        col4.metric("Extracted Ground Heat", f"{last_Q_evap:.2f} kW")

        tab1, tab2, tab3 = st.tabs(["📉 P-h Diagram", "📊 Sensitivity Analysis", "🧮 State Points Table"])

        with tab1:
            h_fluid, h_gas, p_sat_all = build_ph_dome(refrigerant)
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=h_fluid, y=p_sat_all, mode='lines', name='Saturated Liquid', line=dict(color='blue', width=2)))
            fig.add_trace(go.Scatter(x=h_gas, y=p_sat_all, mode='lines', name='Saturated Vapor', line=dict(color='red', width=2)))

            cycle_h = [cycle['h1_kj'], cycle['h2_kj'], cycle['h3_kj'], cycle['h4_kj'], cycle['h1_kj']]
            cycle_p = [cycle['P_evap_bar'], cycle['P_cond_bar'], cycle['P_cond_bar'], cycle['P_evap_bar'], cycle['P_evap_bar']]

            fig.add_trace(go.Scatter(
                x=cycle_h, y=cycle_p, mode='lines+markers+text',
                name='Heat Pump Cycle',
                text=['State 1 (Inlet)', 'State 2 (Outlet)', 'State 3 (Condenser Out)', 'State 4 (Evap In)', ''],
                textposition='top right',
                line=dict(color='black', width=3, dash='solid'),
                marker=dict(size=8, color='black')
            ))
            fig.update_layout(
                title=f"Pressure-Enthalpy (P-h) Diagram for {refrigerant}",
                xaxis_title="Enthalpy h (kJ/kg)",
                yaxis_title="Pressure P (bar)",
                height=650,
                hovermode="closest",
                legend=dict(x=0.02, y=0.98)
            )
            st.plotly_chart(fig, use_container_width=True)

        with tab2:
            st.subheader(f"Sensitivity: Heating COP vs {sens_var}")
            if sens_var == "Evaporating Temperature":
                x_vals = np.linspace(-t_cond_c, t_cond_c, 30)
                cops = [
                    get_cycle_points(refrigerant, x, t_cond_c, superheat_k, subcooling_k, eta_is)['q_cond_kj'] /
                    get_cycle_points(refrigerant, x, t_cond_c, superheat_k, subcooling_k, eta_is)['w_comp_kj']
                    for x in x_vals if x < t_cond_c
                ]
                x_label = "Evaporating Temperature (°C)"
            elif sens_var == "Condensing Temperature":
                x_vals = np.linspace(T_crit_C, T_crit_C + 50, 30) if is_transcritical else np.linspace(0, T_crit_C - 1, 30)
                cops = [
                    get_cycle_points(refrigerant, t_evap_c, x, superheat_k, subcooling_k, eta_is)['q_cond_kj'] /
                    get_cycle_points(refrigerant, t_evap_c, x, superheat_k, subcooling_k, eta_is)['w_comp_kj']
                    for x in x_vals if x > t_evap_c
                ]
                x_label = "Condensing Temperature (°C)"
            elif sens_var == "Compressor Efficiency":
                x_vals = np.linspace(0.5, 0.95, 20)
                cops = [
                    get_cycle_points(refrigerant, t_evap_c, t_cond_c, superheat_k, subcooling_k, x)['q_cond_kj'] /
                    get_cycle_points(refrigerant, t_evap_c, t_cond_c, superheat_k, subcooling_k, x)['w_comp_kj']
                    for x in x_vals
                ]
                x_label = "Isentropic Efficiency"
            else:
                x_vals = np.linspace(0, 20, 20)
                cops = [
                    get_cycle_points(refrigerant, t_evap_c, t_cond_c, x, subcooling_k, eta_is)['q_cond_kj'] /
                    get_cycle_points(refrigerant, t_evap_c, t_cond_c, x, subcooling_k, eta_is)['w_comp_kj']
                    for x in x_vals
                ]
                x_label = "Superheating (K)"

            sens_df = pd.DataFrame({x_label: x_vals[:len(cops)], "Heating COP": cops})
            sens_fig = go.Figure()
            sens_fig.add_trace(go.Scatter(
                x=sens_df[x_label], y=sens_df["Heating COP"],
                mode='lines+markers', line=dict(color='firebrick', width=3)
            ))
            sens_fig.update_layout(
                title=f"Impact of {sens_var} on Coefficient of Performance (COP)",
                xaxis_title=x_label,
                yaxis_title="COP (Heating)",
                height=500
            )
            st.plotly_chart(sens_fig, use_container_width=True)

        with tab3:
            st.subheader("Thermodynamic State Points")
            state_data = pd.DataFrame({
                "State Point": ["1 (Compressor In)", "2 (Compressor Out)", "3 (Expansion In)", "4 (Evaporator In)"],
                "Pressure (bar)": [cycle['P_evap_bar'], cycle['P_cond_bar'], cycle['P_cond_bar'], cycle['P_evap_bar']],
                "Enthalpy (kJ/kg)": [cycle['h1_kj'], cycle['h2_kj'], cycle['h3_kj'], cycle['h4_kj']]
            })
            st.dataframe(state_data.style.format({"Pressure (bar)": "{:.2f}", "Enthalpy (kJ/kg)": "{:.2f}"}))

    # --------------------------------------------------------------------------
    # OPTION 3: TWO-STAGE TESPY HEAT PUMP
    # --------------------------------------------------------------------------
    else:
        st.title("♨️ Two-Stage Heat Pump & Coaxial BHE Analysis (TESPy)")
        st.markdown("Simulate a two-stage industrial heat pump with intercooling and consumer loop using **TESPy**, coupled with the Coaxial BHE.")

        try:
            from tespy.networks import Network
            from tespy.connections import Connection
            from tespy.components import (
                Valve, Drum, HeatExchanger, Source, Sink, MovingBoundaryHeatExchanger,
                Compressor, Splitter, Merge, Pump, CycleCloser, SimpleHeatExchanger
            )
            from tespy.tools.characteristics import CharLine
            from tespy.tools.characteristics import load_default_char as ldc
        except ImportError:
            st.error("TESPy library not found. Please install it using `pip install tespy`.")
            st.stop()

        REFRIGERANT_NAMES = {
            "Ammonia (R717)": "NH3",
            "Propane (R290)": "R290",
            "Tetrafluoroethane (R134a)": "R134a",
            "Difluoromethane (R32)": "R32",
            "2,3,3,3-Tetrafluoropropene (R1234yf)": "R1234yf"
        }

        selected_ref_label = st.sidebar.selectbox("Select Working Fluid", list(REFRIGERANT_NAMES.keys()), index=0)
        working_fluid = REFRIGERANT_NAMES[selected_ref_label]

        T_crit_C = PropsSI('Tcrit', working_fluid) - 273.15
        P_crit_bar = PropsSI('Pcrit', working_fluid) / 1e5
        st.sidebar.markdown(f"**Critical Point:** {T_crit_C:.2f} °C | {P_crit_bar:.2f} bar")
        st.sidebar.markdown("---")

        st.sidebar.header("1. Heat Source (Evaporator Side)")
        use_cbhe_data = False
        if st.session_state.get("sim_run_completed"):
            use_cbhe_data = st.sidebar.checkbox("Use Transient CBHE Results", value=True, key="cbhe_tespy")

        if use_cbhe_data:
            res = st.session_state.sim_results
            t_source_in = float(res['Tout'][-1])
            bhe_q_avail = float(res['Q_kW'][-1])
            st.sidebar.success(
                f"**BHE Input Active:**\n"
                f"- BHE Outlet Temp: {t_source_in:.2f} °C\n"
                f"- BHE Extracted Heat: {bhe_q_avail:.2f} kW"
            )
        else:
            t_source_in = st.sidebar.slider("Heat Source Inlet Temp (°C)", 5.0, 45.0, 15.0, 0.5)

        t_source_out = st.sidebar.slider(
            "Heat Source Outlet Temp (°C)",
            min_value=-5.0,
            max_value=float(t_source_in - 1.0),
            value=min(9.0, float(t_source_in - 2.0)),
            step=0.5
        )

        st.sidebar.header("2. Consumer Loop (Condenser Side)")
        q_consumer_kw = st.sidebar.number_input("Consumer Heating Demand (kW)", 10.0, 2000.0, 230.0, step=10.0)
        t_cons_return = st.sidebar.slider("Consumer Return Temp (°C)", 20.0, 80.0, 60.0, 1.0)
        t_cons_supply = st.sidebar.slider("Consumer Supply Temp (°C)", 40.0, 110.0, 90.0, 1.0)

        if t_cons_supply <= t_cons_return:
            st.sidebar.error("Consumer Supply Temp must be higher than Return Temp!")
            st.stop()

        st.sidebar.header("3. Cycle Design Parameters")
        eta_comp = st.sidebar.slider("Compressor Isentropic Efficiency (%)", 60, 95, 80, 1) / 100.0
        td_pinch_cd = st.sidebar.slider("Condenser Pinch ΔT (K)", 2.0, 20.0, 10.0, 0.5)
        ttd_l_ev = st.sidebar.slider("Evaporator Lower Terminal ΔT (K)", 2.0, 15.0, 5.0, 0.5)
        ttd_u_su = st.sidebar.slider("Superheater Upper Terminal ΔT (K)", 2.0, 15.0, 5.0, 0.5)
        t_ic_out = st.sidebar.slider("Intercooler Cooling Water Out (°C)", 15.0, 50.0, 30.0, 1.0)
        run_offdesign = st.sidebar.checkbox("Run Off-Design Simulation", value=True)

        @st.cache_data(show_spinner=True)
        def run_tespy_heat_pump(
            fluid, t_src_in, t_src_out, q_cons, t_ret, t_sup,
            eta_s, pinch_cd, ttd_ev, ttd_su, t_ic, offdesign_flag
        ):
            nw = Network()
            nw.units.set_defaults(
                temperature="degC", pressure="bar", enthalpy="kJ/kg",
                power="kW", heat="kW", pressure_difference="bar"
            )

            c_in = Source("cycle inlet")
            cd = MovingBoundaryHeatExchanger("condenser")
            va = Sink("valve dummy")
            cons_closer = CycleCloser("consumer cycle closer")
            rp = Pump("recirculation pump")
            cons = SimpleHeatExchanger("consumer")

            c0 = Connection(c_in, "out1", cd, "in1", label="0")
            c1 = Connection(cd, "out1", va, "in1", label="1")

            c20 = Connection(cons_closer, "out1", rp, "in1", label="20")
            c21 = Connection(rp, "out1", cd, "in2", label="21")
            c22 = Connection(cd, "out2", cons, "in1", label="22")
            c23 = Connection(cons, "out1", cons_closer, "in1", label="23")

            nw.add_conns(c0, c1, c20, c21, c22, c23)

            cd.set_attr(pr1=0.99, pr2=0.99)
            rp.set_attr(eta_s=0.75)
            cons.set_attr(pr=0.99, Q=-abs(q_cons))

            t_crit_fluid = PropsSI("Tcrit", fluid) - 273.15
            t_dew_init = min(t_sup + 5.0, t_crit_fluid - 5.0)

            c0.set_attr(T=t_dew_init + 40.0, T_dew=t_dew_init, fluid={fluid: 1})
            c1.set_attr(x=0)
            c20.set_attr(T=t_ret, p=2.0, fluid={"water": 1})
            c22.set_attr(T=t_sup)
            nw.solve("design")

            amb_in = Source("source ambient")
            amb_out = Sink("sink ambient")
            va = Valve("valve")
            dr = Drum("drum")
            ev = HeatExchanger("evaporator")
            su = HeatExchanger("superheater")
            cp1_sink = Sink("compressor 1 dummy")

            nw.del_conns(c1)
            c1 = Connection(cd, "out1", va, "in1", label="1")
            c2 = Connection(va, "out1", dr, "in1", label="2")
            c3 = Connection(dr, "out1", ev, "in2", label="3")
            c4 = Connection(ev, "out2", dr, "in2", label="4")
            c5 = Connection(dr, "out2", su, "in2", label="5")
            c6 = Connection(su, "out2", cp1_sink, "in1", label="6")
            nw.add_conns(c1, c2, c3, c4, c5, c6)

            c17 = Connection(amb_in, "out1", su, "in1", label="17")
            c18 = Connection(su, "out1", ev, "in1", label="18")
            c19 = Connection(ev, "out1", amb_out, "in1", label="19")
            nw.add_conns(c17, c18, c19)

            ev.set_attr(pr1=0.99)
            su.set_attr(pr1=0.99, pr2=0.99)

            c1.set_attr(x=0)
            c4.set_attr(x=0.9, T=t_src_out - ttd_ev)
            c6.set_attr(td_dew=5)

            c17.set_attr(T=t_src_in, fluid={"water": 1})
            c19.set_attr(T=t_src_out, p=1.013)
            nw.solve("design")

            p_cond_val = c1.p.val
            p_evap_val = c5.p.val
            h_evap_val = c5.h.val

            if np.isnan(p_cond_val) or np.isnan(p_evap_val) or np.isnan(h_evap_val):
                raise ValueError(
                    f"Pre-solve failed to initialize pressures (p_cond={p_cond_val}, p_evap={p_evap_val}). "
                    "Check that source/sink temperatures are within the fluid's two-phase dome."
                )

            cp1 = Compressor("compressor 1")
            cp2 = Compressor("compressor 2")
            ic = HeatExchanger("intermittent cooling")
            hsp = Pump("heat source pump")
            sp = Splitter("splitter")
            me = Merge("merge")
            cv = Valve("control valve")
            hs = Source("ambient intake")
            cc = CycleCloser("heat pump cycle closer")

            nw.del_conns(c0, c6, c17)
            c6 = Connection(su, "out2", cp1, "in1", label="6")
            c7 = Connection(cp1, "out1", ic, "in1", label="7")
            c8 = Connection(ic, "out1", cp2, "in1", label="8")
            c9 = Connection(cp2, "out1", cc, "in1", label="9")
            c0 = Connection(cc, "out1", cd, "in1", label="0")

            c11 = Connection(hs, "out1", hsp, "in1", label="11")
            c12 = Connection(hsp, "out1", sp, "in1", label="12")
            c13 = Connection(sp, "out1", ic, "in2", label="13")
            c14 = Connection(ic, "out2", me, "in1", label="14")
            c15 = Connection(sp, "out2", cv, "in1", label="15")
            c16 = Connection(cv, "out1", me, "in2", label="16")
            c17 = Connection(me, "out1", su, "in1", label="17")
            nw.add_conns(c6, c7, c8, c9, c0, c11, c12, c13, c14, c15, c16, c17)

            pr = (p_cond_val / p_evap_val) ** 0.5
            cp1.set_attr(pr=pr)
            ic.set_attr(pr1=0.99, pr2=0.98)
            hsp.set_attr(eta_s=0.75)

            c0.set_attr(T_dew=t_dew_init, fluid={fluid: 1})
            c6.set_attr(td_dew=5)
            c8.set_attr(td_dew=5)
            c7.set_attr(h=h_evap_val * 1.15)
            c9.set_attr(h=h_evap_val * 1.25)
            c11.set_attr(p=1.013, T=t_src_in, fluid={"water": 1})
            c14.set_attr(T=t_ic)
            nw.solve("design")

            c0.set_attr(T_dew=None)
            cd.set_attr(td_pinch=pinch_cd)
            c4.set_attr(T=None)
            ev.set_attr(ttd_l=ttd_ev)
            c6.set_attr(td_dew=None)
            su.set_attr(ttd_u=ttd_su)
            c7.set_attr(h=None)
            cp1.set_attr(eta_s=eta_s)
            c9.set_attr(h=None)
            cp2.set_attr(eta_s=eta_s)
            c8.set_attr(h=None, td_dew=4)
            nw.solve("design")

            design_path = os.path.join(tempfile.gettempdir(), "tespy_hp_design_state")
            nw.save(design_path)

            if offdesign_flag:
                cp1.set_attr(design=["eta_s"], offdesign=["eta_s_char"])
                cp2.set_attr(design=["eta_s"], offdesign=["eta_s_char"])
                rp.set_attr(design=["eta_s"], offdesign=["eta_s_char"])
                hsp.set_attr(design=["eta_s"], offdesign=["eta_s_char"])
                cons.set_attr(design=["pr"], offdesign=["zeta_d4"])
                cd.set_attr(
                    design=["pr2", "td_pinch"], offdesign=["zeta2_d4", "UA_cecchinato"],
                    alpha_ratio=1, area_ratio=1, re_exp_cold=0.8, re_exp_hot=0.50
                )
                UA_char1 = ldc("HeatExchanger", "UA_char1", "DEFAULT", CharLine)
                UA_char2 = ldc("HeatExchanger", "UA_char2", "EVAPORATING FLUID", CharLine)
                ev.set_attr(UA_char1=UA_char1, UA_char2=UA_char2, design=["pr1", "ttd_l"], offdesign=["zeta1_d4", "UA_char"])
                su.set_attr(design=["pr1", "pr2", "ttd_u"], offdesign=["zeta1_d4", "zeta2_d4", "UA_char"])
                ic.set_attr(design=["pr1", "pr2"], offdesign=["zeta1_d4", "zeta2_d4", "UA_char"])
                c14.set_attr(design=["T"])
                nw.solve("offdesign", design_path=design_path)

            q_cond_kw = abs(cd.Q.val)
            q_evap_kw = abs(ev.Q.val) + abs(su.Q.val)
            p_cp1_kw = cp1.P.val
            p_cp2_kw = cp2.P.val
            p_pumps_kw = rp.P.val + hsp.P.val
            p_total_kw = p_cp1_kw + p_cp2_kw + p_pumps_kw
            cop_sys = q_cond_kw / p_total_kw
            cop_comp_only = q_cond_kw / (p_cp1_kw + p_cp2_kw)

            conn_rows = []
            for conn in nw.conns["object"]:
                fluid_name = max(conn.fluid.val, key=conn.fluid.val.get)
                conn_rows.append({
                    "Connection": conn.label,
                    "From -> To": f"{conn.source.label} → {conn.target.label}",
                    "Fluid": fluid_name,
                    "Mass Flow (kg/s)": conn.m.val,
                    "Pressure (bar)": conn.p.val,
                    "Temp (°C)": conn.T.val,
                    "Enthalpy (kJ/kg)": conn.h.val,
                    "Vapor Quality (x)": conn.x.val if conn.x.val is not None else np.nan
                })

            ref_labels = ["6", "7", "8", "9", "0", "1", "2", "3", "5", "6"]
            ref_map = {c.label: c for c in nw.conns["object"]}
            ph_names = [f"State {lbl}" for lbl in ref_labels]
            ph_names[-1] = ""

            return {
                "q_cond_kw": q_cond_kw,
                "q_evap_kw": q_evap_kw,
                "p_cp1_kw": p_cp1_kw,
                "p_cp2_kw": p_cp2_kw,
                "p_pumps_kw": p_pumps_kw,
                "p_total_kw": p_total_kw,
                "cop_sys": cop_sys,
                "cop_comp_only": cop_comp_only,
                "m_ref_kgs": c0.m.val,
                "df_conns": pd.DataFrame(conn_rows),
                "ph_h": [ref_map[lbl].h.val for lbl in ref_labels],
                "ph_p": [ref_map[lbl].p.val for lbl in ref_labels],
                "ph_names": ph_names
            }

        with st.spinner("Solving TESPy two-stage heat pump network..."):
            try:
                hp_res = run_tespy_heat_pump(
                    working_fluid, t_source_in, t_source_out, q_consumer_kw,
                    t_cons_return, t_cons_supply, eta_comp, td_pinch_cd,
                    ttd_l_ev, ttd_u_su, t_ic_out, run_offdesign
                )
            except Exception as e:
                st.error(f"❌ TESPy Solver Error: {e}")
                st.info("Tip: Try adjusting the temperature levels so pinch points remain physically valid.")
                st.stop()

        if use_cbhe_data and hp_res["q_evap_kw"] > bhe_q_avail:
            st.warning(
                f"⚠️ **BHE Thermal Deficit:** The heat pump evaporator requires **{hp_res['q_evap_kw']:.2f} kW**, "
                f"which exceeds the single CBHE extraction rate of **{bhe_q_avail:.2f} kW** "
                f"(~{int(np.ceil(hp_res['q_evap_kw'] / max(bhe_q_avail, 0.1)))} boreholes needed in parallel)."
            )

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("System COP (incl. Pumps)", f"{hp_res['cop_sys']:.2f}", f"Comp COP: {hp_res['cop_comp_only']:.2f}")
        col2.metric("Total Power Input", f"{hp_res['p_total_kw']:.2f} kW", f"Pumps: {hp_res['p_pumps_kw']:.2f} kW")
        col3.metric("Condenser Heat Output", f"{hp_res['q_cond_kw']:.2f} kW")
        col4.metric("Evaporator + SH Heat", f"{hp_res['q_evap_kw']:.2f} kW")
        col5.metric("Refrigerant Flow", f"{hp_res['m_ref_kgs'] * 3600:.1f} kg/h")

        st.markdown("---")
        tab1, tab2, tab3 = st.tabs(["📉 P-h Cycle Diagram", "📊 Parametric Sensitivity", "🧮 TESPy Stream Table"])

        with tab1:
            h_fluid, h_gas, p_sat_all = build_ph_dome(working_fluid)
            fig_ph = go.Figure()
            fig_ph.add_trace(go.Scatter(x=h_fluid, y=p_sat_all, mode='lines', name='Saturated Liquid', line=dict(color='blue', width=2)))
            fig_ph.add_trace(go.Scatter(x=h_gas, y=p_sat_all, mode='lines', name='Saturated Vapor', line=dict(color='red', width=2)))
            fig_ph.add_trace(go.Scatter(
                x=hp_res["ph_h"], y=hp_res["ph_p"],
                mode='lines+markers+text',
                name='Two-Stage Cycle (TESPy)',
                text=hp_res["ph_names"],
                textposition='top right',
                line=dict(color='black', width=3),
                marker=dict(size=8, color='black')
            ))
            fig_ph.update_layout(
                title=f"Pressure-Enthalpy (P-h) Diagram — {selected_ref_label}",
                xaxis_title="Enthalpy h (kJ/kg)",
                yaxis_title="Pressure P (bar)",
                yaxis_type="log",
                height=620,
                hovermode="closest"
            )
            st.plotly_chart(fig_ph, use_container_width=True)

        with tab2:
            st.subheader("Parametric Sensitivity on System COP")
            sens_choice = st.selectbox(
                "Select Parameter to Sweep",
                ["Heat Source Inlet Temperature (°C)", "Consumer Supply Temperature (°C)", "Compressor Isentropic Efficiency (%)"]
            )
            x_vals, y_cops, y_power = [], [], []

            if sens_choice == "Heat Source Inlet Temperature (°C)":
                sweep_range = np.linspace(max(t_source_out + 1.5, 8.0), 40.0, 8)
                for val in sweep_range:
                    try:
                        r = run_tespy_heat_pump(
                            working_fluid, float(val), t_source_out, q_consumer_kw,
                            t_cons_return, t_cons_supply, eta_comp, td_pinch_cd,
                            ttd_l_ev, ttd_u_su, t_ic_out, False
                        )
                        x_vals.append(val)
                        y_cops.append(r["cop_sys"])
                        y_power.append(r["p_total_kw"])
                    except Exception:
                        pass
            elif sens_choice == "Consumer Supply Temperature (°C)":
                sweep_range = np.linspace(t_cons_return + 10.0, 105.0, 8)
                for val in sweep_range:
                    try:
                        r = run_tespy_heat_pump(
                            working_fluid, t_source_in, t_source_out, q_consumer_kw,
                            t_cons_return, float(val), eta_comp, td_pinch_cd,
                            ttd_l_ev, ttd_u_su, t_ic_out, False
                        )
                        x_vals.append(val)
                        y_cops.append(r["cop_sys"])
                        y_power.append(r["p_total_kw"])
                    except Exception:
                        pass
            else:
                sweep_range = np.linspace(65, 92, 8)
                for val in sweep_range:
                    try:
                        r = run_tespy_heat_pump(
                            working_fluid, t_source_in, t_source_out, q_consumer_kw,
                            t_cons_return, t_cons_supply, float(val) / 100.0, td_pinch_cd,
                            ttd_l_ev, ttd_u_su, t_ic_out, False
                        )
                        x_vals.append(val)
                        y_cops.append(r["cop_sys"])
                        y_power.append(r["p_total_kw"])
                    except Exception:
                        pass

            fig_sens = make_subplots(specs=[[{"secondary_y": True}]])
            fig_sens.add_trace(
                go.Scatter(x=x_vals, y=y_cops, name="System COP", mode="lines+markers", line=dict(color="firebrick", width=3)),
                secondary_y=False
            )
            fig_sens.add_trace(
                go.Scatter(x=x_vals, y=y_power, name="Total Power (kW)", mode="lines+markers", line=dict(color="royalblue", width=2, dash="dash")),
                secondary_y=True
            )
            fig_sens.update_xaxes(title_text=sens_choice)
            fig_sens.update_yaxes(title_text="System COP", secondary_y=False)
            fig_sens.update_yaxes(title_text="Total Power Input (kW)", secondary_y=True)
            fig_sens.update_layout(height=480, title=f"Sensitivity Analysis: {sens_choice}")
            st.plotly_chart(fig_sens, use_container_width=True)

        with tab3:
            st.subheader("TESPy Network Connection Results")
            st.dataframe(
                hp_res["df_conns"].style.format({
                    "Mass Flow (kg/s)": "{:.4f}",
                    "Pressure (bar)": "{:.2f}",
                    "Temp (°C)": "{:.2f}",
                    "Enthalpy (kJ/kg)": "{:.2f}",
                    "Vapor Quality (x)": "{:.3f}"
                }),
                use_container_width=True
            )



elif app_mode == "System Monitor (Coming Soon)":
    st.header("📊 Real-Time System Monitoring")
    st.info("This feature will integrate sensor data, indoor/outdoor temperatures, and real-time COP tracking.")
