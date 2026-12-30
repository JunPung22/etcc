# M0609로 연습하는 Jetson용 ROS 2 Docker 배포

M0609 로봇 소프트웨어를 활용한 **SDM Docker화 사전 연습**이다. 실제 SDM 소프트웨어는 포함하지 않는다. Jetson 한 대에서 ROS 2 작업 공간과 영상 인식 환경을 이미지로 빌드하고, 장비를 구동하지 않고 검사한 뒤 TAR로 저장하고 복원하는 과정을 다룬다.

**시작 전에** 공통 이미지까지는 이 디렉터리의 파일로 빌드할 수 있다. 최종 이미지에는 별도로 사용 권한을 확보한 드라이버, `tomato_m0609` 소스와 모델이 필요하다. 이미 신뢰할 수 있는 TAR와 체크섬을 받았다면 [복원 절차](#restore)부터 진행한다.

## 1. 기준 환경

| 항목 | 검증에 사용한 환경 |
| --- | --- |
| 하드웨어 | NVIDIA Jetson AGX Orin Developer Kit, ARM64 (`aarch64`) |
| 운영체제 | Ubuntu 22.04.5 LTS, L4T 36.5.2 |
| NVIDIA 라이브러리 | CUDA 12.6, cuDNN 9.3.0.75, TensorRT 10.3.0.30 |
| 카메라 SDK | ZED SDK 5.3.0 |
| ROS / Python | ROS 2 Humble, Cyclone DDS, Python 3.10.12 |
| 영상 인식 | PyTorch 2.9.1+cpu, Transformers 5.10.1, NumPy 1.26.4 |

호스트에 Docker와 Jetson용 NVIDIA 컨테이너 런타임이 준비되어 있어야 한다. 아래 예시는 Docker 사용 권한이 있는 계정의 Bash를 기준으로 한다. 빌드에는 이미지 레지스트리, GitHub, APT, rosdep, PyPI, PyTorch 저장소 접속이 필요하다. 빌드 캐시와 이미지, TAR를 함께 보관할 여유 공간을 확보한다.

다음 명령으로 CPU 아키텍처, L4T 버전, Docker 서버 접근과 사용 가능한 런타임을 확인한다.

```bash
uname -m
head -n 1 /etc/nv_tegra_release
docker version
docker info --format '{{json .Runtimes}}'
```

## 2. 이미지와 디렉터리 구성

| 순서 | 이미지 | 역할 |
| --- | --- | --- |
| 1 | `stereolabs/zed:5.3.0-devel-l4t-r36.5` | Jetson용 ZED 개발 기반 |
| 2 | `sdm-base-study:v1` | `Dockerfile.base`에서 ROS 2 Humble, Cyclone DDS, colcon, rosdep 설치 |
| 3 | `sdm-prototype-study:v1.0` | `Dockerfile`에서 MoveIt과 ros2_control 설치, 패키지 빌드, SegFormer CPU 환경과 검사 스크립트 구성 |

저장소를 받은 뒤 **이후 호스트 명령은 모두 `m0609-docker-prototype`에서** 실행한다. 이미 저장소가 있다면 해당 디렉터리로 이동만 한다.

```bash
git clone https://github.com/JunPung22/etcc.git
cd etcc/m0609-docker-prototype
```

```text
m0609-docker-prototype/
├── README.md
├── Dockerfile.base
├── Dockerfile
├── entrypoint.sh
├── requirements-vision.txt
├── .gitignore
├── .dockerignore
├── scripts/
│   ├── test_offline.py
│   └── check_vision.py
├── src/                            로컬 준비, Git 제외
│   ├── doosan-robot2/
│   ├── onrobot-ros2/
│   └── tomato_m0609/
│       ├── package.xml
│       ├── tomato_m0609/
│       │   ├── detector.py
│       │   └── segmentation.py
│       └── models/tomato_segformer.pt
└── release/                        로컬 저장, Git 제외
```

`.gitignore`는 위 공개 파일 9개만 허용한다. `.dockerignore`는 빌드에 사용할 로컬 패키지와 모델 등을 선별한다. `COPY src/ src/`로 복사한 소스, 정적 라이브러리와 모델은 **최종 이미지 및 TAR에도 들어간다**. 공개 저장소에 TAR를 첨부하지 않는다. 다른 사람에게 이미지를 제공하기 전에는 기반 이미지와 포함 자료의 배포 조건도 확인한다.

## 3. 소스와 모델 준비

| 로컬 입력 | 확인한 버전과 출처 | 공개본에서 제외한 이유 |
| --- | --- | --- |
| [doosan-robot2](https://github.com/DoosanRobotics/doosan-robot2) | Humble 계열, 커밋 `385f2a2231109c1b97c7b5cc6a711cd61dbcfa09` | 루트 LICENSE는 BSD-3-Clause, 개별 패키지는 BSD 또는 Apache-2.0 표기. 정적 라이브러리 등 개별 파일의 배포 범위는 별도 확인 필요 |
| [onrobot-ros2](https://github.com/ABC-iRobotics/onrobot-ros2) | `onrobot_rg_control` 2.0.0, `onrobot_rg_msgs` 1.0.0 | MIT 표기. 검증본에 Git 이력이 없어 원본 커밋과 로컬 수정 범위를 특정할 수 없음 |
| `tomato_m0609` | 0.1.0, 기존 M0609 작업 공간에서 확보 | package.xml과 setup.py에 Apache-2.0 표기. 로컬 설정과 모델을 포함한 전체 자료의 공개 범위 미확인 |
| `tomato_segformer.pt` | 프로젝트 관리자가 제공하는 승인된 체크포인트 | 가중치의 별도 재배포 허가를 확인하지 못함 |

### 방법 A. 기존 M0609 작업 공간이 있는 경우

원본을 보존하려면 새 빌드 디렉터리에서 아래 명령으로 세 디렉터리를 복사한다. `src`가 이미 있으면 복사를 중단한다. `~/m0609_ws/src` 대신 동일한 검증본을 보관한 경로를 지정할 수 있다.

```bash
(
  set -e
  source_dir="$HOME/m0609_ws/src"
  mkdir src
  cp -a "$source_dir"/{doosan-robot2,onrobot-ros2,tomato_m0609} src/
)
```

### 방법 B. 드라이버를 따로 준비하는 경우

새 디렉터리에서 아래 명령으로 Doosan의 검증 커밋을 선택하고 OnRobot 소스를 가져온다. OnRobot의 현재 기본 브랜치는 검증본과 다를 수 있다. 위 두 패키지 버전과 `pymodbus==3.9.2` 호환성을 확인하고, 동일한 재현이 필요하면 검증 당시 사본을 요청한다.

```bash
(
  set -e
  mkdir src
  git clone https://github.com/DoosanRobotics/doosan-robot2.git src/doosan-robot2
  git -C src/doosan-robot2 checkout --detach 385f2a2231109c1b97c7b5cc6a711cd61dbcfa09
  git clone https://github.com/ABC-iRobotics/onrobot-ros2.git src/onrobot-ros2
)
```

프로젝트 관리자로부터 사용이 허가된 `tomato_m0609` 패키지 전체를 받아 `src/tomato_m0609/`에 둔다. `setup.py`, `setup.cfg`, `resource/`, `config/`, `launch/`와 Python 모듈을 포함한다. 모델은 `src/tomato_m0609/models/tomato_segformer.pt`에 둔다. 공개 다운로드 주소는 확인되지 않았다.

### 공통 입력 검사

`dsr_common2`는 Humble용 ARM64 정적 라이브러리를 사용한다. 누락된 경우 해당 드라이버 버전에 맞는 파일을 공급자로부터 확보한다. 모델은 `format`이 `tomato-unified-v1`이고 `classes`, `model_config`, `state_dict`를 포함해야 한다. 검증 스크립트는 `Light Red`, `Red` 클래스를 조회한다. 신뢰할 수 있는 출처의 파일만 사용한다.

다음 명령으로 9개 패키지의 매니페스트와 주요 입력 파일이 비어 있지 않은지 검사한다. 실패 시 경로를 바로잡고 다시 검사한다.

```bash
(
  set -e
  for f in \
    src/doosan-robot2/{dsr_bringup2,dsr_common2,dsr_controller2,dsr_hardware2,dsr_msgs2}/package.xml \
    src/doosan-robot2/dsr_moveit2/dsr_moveit_config_m0609/package.xml \
    src/doosan-robot2/dsr_common2/lib/humble/arm64/libDRFL.a \
    src/onrobot-ros2/{onrobot_rg_control,onrobot_rg_msgs}/package.xml \
    src/tomato_m0609/{package.xml,setup.py,tomato_m0609/detector.py,tomato_m0609/segmentation.py,models/tomato_segformer.pt}
  do
    test -s "$f" || { echo "누락 또는 빈 파일 $f" >&2; exit 1; }
  done
  echo "입력 파일 확인 완료"
)
```

## 4. 공통 이미지와 최종 이미지 빌드

먼저 공통 개발 이미지를 만든다. 마지막 점은 현재 디렉터리를 빌드 컨텍스트로 지정한다. 두 빌드는 같은 Docker 데몬에서 순서대로 실행한다. 기존에 같은 태그를 사용 중이라면 먼저 다른 이름으로 보존한다.

```bash
docker build -f Dockerfile.base -t sdm-base-study:v1 .
```

입력 검사를 마친 뒤 최종 이미지를 만들고 태그와 플랫폼을 확인한다.

```bash
docker build -f Dockerfile -t sdm-prototype-study:v1.0 .
docker image inspect sdm-prototype-study:v1.0 --format '{{.Os}}/{{.Architecture}} {{.Id}}'
```

기대 플랫폼은 `linux/arm64`다. Dockerfile의 `TARGET_PACKAGES` 5개와 작업 공간 내 의존성 4개를 `colcon build --packages-up-to`로 빌드한다. 병렬 작업 수는 2이고 CMake 테스트 빌드는 비활성화되어 있다. APT 패키지와 ROS 저장소 설정 패키지의 최신 버전은 시점에 따라 달라질 수 있다.

## 5. 컨테이너 실행

다음 명령으로 외부 네트워크를 차단한 대화형 셸을 연다. 실제 센서나 로봇 장치를 전달하지 않는다. `entrypoint.sh`가 `/opt/ros/humble/setup.bash`와 `/workspace/install/setup.bash`를 순서대로 불러온다. Cyclone DDS는 실행 시 명시적으로 선택한다.

```bash
docker run --rm -it --network none --runtime nvidia \
  -e RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  --name m0609-check sdm-prototype-study:v1.0
```

**6~9절은 컨테이너 안에서** 실행한다. 검사에 실패하면 출력을 확인하고 해당 단계부터 다시 진행한다. 두 Python 스크립트는 `assert`를 사용하므로 `python -O`나 `PYTHONOPTIMIZE`를 사용하지 않는다.

## 6. ROS 2 패키지 9개 확인

다음 명령은 각 패키지의 설치 경로를 조회한다. 모두 `/workspace/install/` 아래에 있어야 한다. Cyclone DDS 구현은 ROS 기본 설치 경로에서 별도로 확인한다.

```bash
(
  set -e
  for pkg in dsr_bringup2 dsr_common2 dsr_controller2 dsr_hardware2 \
             dsr_moveit_config_m0609 dsr_msgs2 onrobot_rg_control onrobot_rg_msgs tomato_m0609
  do
    prefix=$(ros2 pkg prefix "$pkg")
    echo "$pkg $prefix"
    [[ "$prefix" == /workspace/install/* ]] || exit 1
  done
  ros2 pkg prefix rmw_cyclonedds_cpp
  echo "ROS 2 패키지 9개와 Cyclone DDS 설치 확인 완료"
)
```

## 7. Python 의존성 확인

시스템 Python에서 ROS 2와 영상 처리 모듈을 불러오고, SegFormer 전용 Python에서도 설치 의존성과 주요 버전을 확인한다. `pip check`의 정상 출력은 `No broken requirements found.`이다.

```bash
python3 -m pip check
python3 -c 'import cairo, cv2, cv_bridge, numpy, pymodbus, rclpy; print(numpy.__version__, pymodbus.__version__)'
"$TOMATO_VISION_PYTHON" -m pip check
"$TOMATO_VISION_PYTHON" -c 'import cv_bridge, numpy, torch, transformers; print(numpy.__version__, torch.__version__, transformers.__version__)'
```

시스템에서 NumPy 1.26.4, pymodbus 3.9.2를 확인한다. 영상 환경의 기대 출력은 `1.26.4 2.9.1+cpu 5.10.1`이다. `TOMATO_VISION_PYTHON`은 `/opt/venvs/m0609-segformer/bin/python`을 가리킨다.

## 8. 오프라인 알고리즘 검사

합성 마스크와 깊이 배열로 익은 과실 선택, 맞닿은 영역 분리, 깊이 중앙값, 추적 ID 유지·만료, 모호한 매칭 제외를 검사한다. ROS 노드를 실행하지 않는다.

```bash
python3 /workspace/src/test_offline.py
```

성공 시 `PASS: ripe semantic mask`로 시작하는 줄이 출력된다.

## 9. SegFormer CPU 추론과 종료

다음 명령은 전용 Python으로 체크포인트를 엄격하게 로드하고, 검은색 더미 영상의 cv_bridge 왕복 변환과 CPU 추론 3회의 출력 크기 및 신뢰도 유한성을 검사한다.

```bash
"$TOMATO_VISION_PYTHON" /workspace/src/check_vision.py --device cpu --size 512
```

세 번 모두 `device=cpu`가 표시되고 마지막에 `Vision preflight passed (no hardware movement).`가 출력되는지 확인한다. 마지막 추론이 0.7초를 넘으면 경고가 표시될 수 있다. 성공 메시지만으로 실시간 처리 성능이나 인식 정확도를 판단할 수 없다.

검사를 마치면 다음 명령으로 셸을 종료한다. `--rm`을 사용했으므로 컨테이너는 자동으로 삭제되고 이미지는 유지된다.

```bash
exit
```

호스트의 다른 터미널에서 실행 중인 검사 컨테이너를 종료하려면 다음 명령을 사용한다.

```bash
docker stop m0609-check
```

<a id="smoke"></a>
## 10. 호스트에서 한 번에 검사하기

다음 명령은 **호스트**에서 새 컨테이너를 실행한다. 처음 실패한 명령에서 중단하고 마지막에 Docker의 종료 코드를 표시한다. 모든 단계가 통과하면 종료 코드는 0이다. 복원 전후에 같은 명령을 사용한다.

```bash
docker run --rm --network none --runtime nvidia \
  -e RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
  sdm-prototype-study:v1.0 bash -ec '
    for pkg in dsr_bringup2 dsr_common2 dsr_controller2 dsr_hardware2 \
               dsr_moveit_config_m0609 dsr_msgs2 onrobot_rg_control onrobot_rg_msgs tomato_m0609
    do
      prefix=$(ros2 pkg prefix "$pkg")
      echo "$pkg $prefix"
      [[ "$prefix" == /workspace/install/* ]] || exit 1
    done
    ros2 pkg prefix rmw_cyclonedds_cpp
    python3 -m pip check
    python3 -c "import cairo, cv2, cv_bridge, numpy, pymodbus, rclpy"
    "$TOMATO_VISION_PYTHON" -m pip check
    python3 /workspace/src/test_offline.py
    "$TOMATO_VISION_PYTHON" /workspace/src/check_vision.py --device cpu --size 512
  '
result=$?
echo "컨테이너 종료 코드 $result"
```

## 11. TAR 저장과 SHA-256 생성

호스트에서 최종 이미지와 태그를 로컬 TAR로 저장하고 같은 디렉터리에 체크섬을 만든다. 두 파일 중 하나라도 존재하면 덮어쓰지 않고 중단한다. 전송할 때는 두 파일을 함께 보관한다.

```bash
(
  set -eC
  umask 077
  mkdir -p release
  cd release
  archive=sdm-prototype-study-v1.0.tar
  test ! -e "$archive" && test ! -e "$archive.sha256" || { echo "기존 배포 파일 확인 필요" >&2; exit 1; }
  docker save sdm-prototype-study:v1.0 > "$archive"
  sha256sum "$archive" > "$archive.sha256"
  sha256sum -c "$archive.sha256"
  ls -lh "$archive" "$archive.sha256"
)
```

기존 검증 TAR는 약 6.5GB였다. 재빌드하면 크기와 체크섬이 달라질 수 있다. 저장이 중단되면 불완전한 파일을 배포하지 않는다.

<a id="restore"></a>
## 12. 체크섬 확인 후 복원과 재실행

호스트의 `release/`에 신뢰할 수 있는 TAR와 SHA-256 파일을 둔다. 같은 태그가 이미 있으면 먼저 기존 이미지 ID를 기록하고 필요한 경우 별도 태그로 보존한다. 체크섬은 파일 변경 여부를 검사하며 제공자의 신원까지 검증하지 않는다.

아래 명령은 체크섬 파일에 적힌 상대 경로를 기준으로 검증한다. `OK`가 나와야 이미지를 불러오고, 이미지 ID와 플랫폼을 출력한다.

```bash
(
  set -e
  cd release
  sha256sum -c sdm-prototype-study-v1.0.tar.sha256
  docker load -i sdm-prototype-study-v1.0.tar
  docker image inspect sdm-prototype-study:v1.0 --format '{{.Os}}/{{.Architecture}} {{.Id}}'
)
```

복원에 성공하면 [10절의 일괄 검사](#smoke)를 다시 실행해 두 테스트 출력과 종료 코드 0을 확인한다. TAR에는 최종 이미지 실행에 필요한 레이어가 들어 있어 별도 소스 복사나 공통 이미지 재빌드가 필요하지 않다.

## 13. 문제 해결 기록

| 증상 | 원인과 대응 |
| --- | --- |
| rosdep에서 `message_generation`, `message_runtime` 해석 실패 | OnRobot의 패키지 선언에 ROS 1 의존성 이름이 남아 있다. Dockerfile에서 두 키와 `ament_python`을 `--skip-keys`에 등록했다. 다른 누락 키는 개별 확인한다. |
| ARM64에서 Gazebo 설치 실패 | `dsr_bringup2`가 선언한 `gazebo_ros`도 건너뛴다. 이 구성의 검증 범위에 Gazebo 시뮬레이션은 포함되지 않는다. |
| OpenCV 또는 cv_bridge를 불러올 때 NumPy ABI 오류 | NumPy 2.x와 기존 모듈의 호환성 문제로 시스템 Python과 영상 환경 모두 NumPy 1.26.4를 사용한다. 두 환경의 버전을 따로 확인한다. |
| PyZED와 NumPy 요구 버전 충돌 | 해당 검사에서 사용하지 않는 `pyzed`만 최종 이미지 빌드 중 제거한다. 호스트의 ZED SDK는 변경하지 않는다. 이 이미지에서는 PyZED 사용을 전제하지 않는다. |
| `No module named cairo` | 최종 Dockerfile에서 APT 패키지 `python3-cairo`를 설치한다. 7절의 시스템 Python 가져오기 검사로 확인한다. |
| SegFormer에서 torch, transformers 또는 ROS 모듈 누락 | 호스트 가상환경을 복사하지 않고 `--system-site-packages`로 전용 환경을 만든다. CPU 전용 인덱스에서 torch를 먼저 설치한 뒤 `requirements-vision.txt`를 적용한다. 9절에서 전용 인터프리터를 사용한다. |
| `docker save` 후 일반 사용자에게 TAR 읽기 권한이 없음 | 관리자 권한으로 출력 파일까지 생성하면 소유자가 root일 수 있다. 11절처럼 현재 사용자 셸에서 리다이렉션으로 파일을 생성한다. Docker에 sudo가 필요한 환경에서도 `sudo docker save sdm-prototype-study:v1.0 > "$archive"`처럼 Docker에만 적용한다. |
| 라이브러리 또는 체크포인트를 찾지 못함 | 3절의 경로와 파일 크기를 확인한다. 모델을 변경했으면 이미지를 다시 빌드한다. `COPY` 이후에는 호스트의 변경이 자동으로 반영되지 않는다. |
| 컨테이너 시작 시 `unknown or invalid runtime name: nvidia` | 1절에서 Docker 데몬의 런타임 목록을 확인하고 Jetson용 런타임이 준비된 환경에서 실행한다. |
| 체크섬 불일치 | 복원을 중단하고 동일한 빌드의 TAR와 체크섬을 다시 확보한다. 손상된 파일에서 체크섬을 새로 만들면 원본과 비교할 수 없다. |

## 14. 버전 이력과 검증 한계

| 이미지 버전 | 변경 내용 |
| --- | --- |
| `sdm-base-study:v1` | ZED 개발 이미지 위에 ROS 2 Humble과 Cyclone DDS, 공통 빌드 도구 구성 |
| `sdm-prototype-study:v1.0` | M0609 관련 9개 패키지 빌드, Python 호환성 조정, SegFormer CPU 환경 분리, 무구동 검사와 TAR 저장·복원 절차 구성 |

**기존 Jetson 한 대에서 수행한 모의 프로젝트의 결과**는 다음과 같다. 이 기록은 공개용으로 정리한 파일을 다른 환경에서 새로 빌드한 결과를 보장하지 않는다.

| 검사 | 당시 결과 |
| --- | --- |
| ROS 2 패키지 빌드 | 9개 성공 |
| Python 의존성 | 검사 성공 |
| 오프라인 알고리즘 | PASS |
| SegFormer | CPU 추론 성공 |
| 테스트 컨테이너 | 종료 코드 0 |
| 이미지 배포 연습 | 약 6.5GB TAR 저장 및 SHA-256 검증 성공 |
| 복원 | 동일한 Jetson에서 이미지 복원 후 테스트 성공 |

**미검증 범위**에는 실제 센서 연결, 로봇팔과 그리퍼 동작, 실차 안전성, 다른 Jetson에서의 호환성, GPU 추론, 실시간 성능 및 실제 영상의 인식 정확도가 포함된다. 이 절차로 실장비 운용 적합성을 판단할 수 없다.
