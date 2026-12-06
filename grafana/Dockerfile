# Grafana + ortağın panolarının kullandığı gauge eklentisi (imaj kurulurken yüklenir: çalışan konteyner internetten bir şey indirmez)
FROM grafana/grafana:11.1.0
ARG GAUGE_PANEL_VERSION=2.0.1
RUN grafana cli plugins install briangann-gauge-panel ${GAUGE_PANEL_VERSION}
