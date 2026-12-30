import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
)

from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import (
    Node,
    PushRosNamespace,
    SetRemap,
    SetParameter,
)

from launch_ros.descriptions import ParameterFile
from nav2_common.launch import RewrittenYaml


def generate_launch_description():

    bringup_dir = get_package_share_directory("pb2025_nav_bringup")
    launch_dir = os.path.join(bringup_dir, "launch")

    # 启动参数
    namespace = LaunchConfiguration("namespace")
    use_sim_time = LaunchConfiguration("use_sim_time")
    params_file = LaunchConfiguration("params_file")
    autostart = LaunchConfiguration("autostart")
    log_level = LaunchConfiguration("log_level")

    # 读取正式仿真参数
    configured_params = ParameterFile(
        RewrittenYaml(
            source_file=params_file,
            root_key=namespace,
            param_rewrites={
                "use_sim_time": use_sim_time,
            },
            convert_types=True,
        ),
        allow_substs=True,
    )

    # 统一创建独立进程节点
    def create_node(package, executable, name):
        return Node(
            package=package,
            executable=executable,
            name=name,
            output="screen",
            parameters=[configured_params],
            arguments=[
                "--ros-args",
                "--log-level",
                log_level,
            ],
        )

    # 1. MID360点云格式转换
    pointcloud_converter = create_node(
        "ign_sim_pointcloud_tool",
        "ign_sim_pointcloud_tool_node",
        "ign_sim_pointcloud_tool",
    )

    # 2. Point-LIO输出接口
    loam_interface = create_node(
        "loam_interface",
        "loam_interface_node",
        "loam_interface",
    )

    # 3. 生成底盘里程计和动态TF
    sensor_scan_generation = create_node(
        "sensor_scan_generation",
        "sensor_scan_generation_node",
        "sensor_scan_generation",
    )

    # 4. 基础地形分析
    terrain_analysis = create_node(
        "terrain_analysis",
        "terrainAnalysis",
        "terrain_analysis",
    )

    # 5. 扩展地形分析
    terrain_analysis_ext = create_node(
        "terrain_analysis_ext",
        "terrainAnalysisExt",
        "terrain_analysis_ext",
    )

    # 6. 复用北极熊原有SLAM启动文件
    # 包含Point-LIO、二维扫描转换、slam_toolbox、
    # map_saver、生命周期管理以及静态map到odom变换
    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(launch_dir, "slam_launch.py")
        ),
        launch_arguments={
            "namespace": namespace,
            "use_sim_time": use_sim_time,
            "params_file": params_file,
            "autostart": autostart,
            "use_respawn": "False",
            "log_level": log_level,
        }.items(),
    )

    # 统一命名空间和TF话题
    slam_group = GroupAction(
        actions=[
            PushRosNamespace(namespace=namespace),

            SetRemap("/tf", "tf"),
            SetRemap("/tf_static", "tf_static"),

            SetParameter(
                name="use_sim_time",
                value=use_sim_time,
            ),

            pointcloud_converter,
            loam_interface,
            sensor_scan_generation,
            terrain_analysis,
            terrain_analysis_ext,
            slam,
        ]
    )

    return LaunchDescription([

        DeclareLaunchArgument(
            "namespace",
            default_value="red_standard_robot1",
        ),

        DeclareLaunchArgument(
            "use_sim_time",
            default_value="True",
        ),

        DeclareLaunchArgument(
            "autostart",
            default_value="True",
        ),

        DeclareLaunchArgument(
            "log_level",
            default_value="info",
        ),

        DeclareLaunchArgument(
            "params_file",
            default_value=os.path.join(
                bringup_dir,
                "config",
                "simulation",
                "nav2_params.yaml",
            ),
        ),

        slam_group,
    ])
