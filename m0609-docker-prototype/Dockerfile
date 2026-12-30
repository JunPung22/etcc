FROM sdm-base-study:v1

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

WORKDIR /workspace

ARG TARGET_PACKAGES="dsr_bringup2 dsr_hardware2 dsr_controller2 dsr_moveit_config_m0609 tomato_m0609"

# 공통 시스템 및 로봇 관련 패키지 설치
RUN apt-get update && \
    apt-get install -y \
        libpoco-dev \
        libopenblas-dev \
        python3-venv \
        python3-opencv \
        python3-numpy \
        ros-humble-moveit \
        ros-humble-ros2-control \
        ros-humble-ros2-controllers && \
    rm -rf /var/lib/apt/lists/*

# 그리퍼 통신 관련 Python 라이브러리
RUN python3 -m pip install --no-cache-dir pymodbus==3.9.2

# 기존 ROS 2 소스코드 복사
COPY src/ src/

# rosdep 초기화
RUN if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then \
        rosdep init; \
    fi && \
    rosdep update --rosdistro humble

# 빌드 대상 패키지의 의존성 설치
RUN source /opt/ros/humble/setup.bash && \
    apt-get update && \
    PACKAGE_PATHS=$(colcon list --base-paths src \
        --packages-up-to ${TARGET_PACKAGES} --paths-only) && \
    test -n "${PACKAGE_PATHS}" && \
    rosdep install \
        --from-paths ${PACKAGE_PATHS} \
        --ignore-src \
        --rosdistro humble \
        --skip-keys "message_runtime message_generation ament_python gazebo_ros" \
        -y && \
    rm -rf /var/lib/apt/lists/*

# NumPy 및 ROS/OpenCV 호환성 유지
RUN python3 -m pip install --no-cache-dir numpy==1.26.4

# ROS 2 소스코드 빌드
RUN source /opt/ros/humble/setup.bash && \
    colcon build \
        --packages-up-to ${TARGET_PACKAGES} \
        --parallel-workers 2 \
        --cmake-args -DBUILD_TESTING=OFF

# Python Cairo 라이브러리 설치
RUN apt-get update && \
    apt-get install -y python3-cairo && \
    rm -rf /var/lib/apt/lists/*

# 사용하지 않는 ZED Python API 제외
RUN python3 -m pip uninstall -y pyzed

# SegFormer 전용 Python 가상환경 생성
RUN python3 -m venv --system-site-packages \
    /opt/venvs/m0609-segformer

# CPU용 PyTorch 설치
RUN /opt/venvs/m0609-segformer/bin/python -m pip install \
    --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu \
    torch==2.9.1+cpu

# 기존 영상 인식 Python 라이브러리 설치
COPY requirements-vision.txt /tmp/requirements-vision.txt

RUN /opt/venvs/m0609-segformer/bin/python -m pip install \
    --no-cache-dir \
    -r /tmp/requirements-vision.txt

# 영상 인식 환경 설정
ENV TOMATO_VISION_PYTHON=/opt/venvs/m0609-segformer/bin/python
ENV TOMATO_MODEL_DEVICE=cpu

# 무구동 검증 스크립트 복사
COPY scripts/test_offline.py /workspace/src/test_offline.py
COPY scripts/check_vision.py /workspace/src/check_vision.py

# ROS 2 실행 환경 설정
COPY entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]

CMD ["/bin/bash"]
