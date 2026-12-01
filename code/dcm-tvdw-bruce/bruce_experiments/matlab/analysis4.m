% 定义三维螺旋的参数
t = trag.sim_time % 参数t，决定旋转的圈数和点的密集度
ankle_l_x = trag.ankle_l_x         
ankle_l_y = trag.ankle_l_y 
ankle_l_z = trag.ankle_l_z
ankle_r_x = trag.ankle_r_x         
ankle_r_y = trag.ankle_r_y 
ankle_r_z = trag.ankle_r_z
body_x = trag.body_x
body_y = trag.body_y
body_z = trag.body_z


% 预设SCI风格的颜色
color_ankle_l = [0, 0.4470, 0.7410];  % 蓝色
color_ankle_r = [0.8500, 0.3250, 0.0980];  % 红色
color_body = [0.9290, 0.6940, 0.1250];  % 金色

% 对应的投影线的颜色
color_ankle_l_proj = color_ankle_l * 0.7;
color_ankle_r_proj = color_ankle_r * 0.7;
color_body_proj = color_body * 0.7;

% 确保颜色值在0到1的范围内
color_ankle_l_proj(color_ankle_l_proj > 1) = 1;
color_ankle_r_proj(color_ankle_r_proj > 1) = 1;
color_body_proj(color_body_proj > 1) = 1;

% 绘制三维轨迹
figure;
plot3(trag.ankle_l_x, trag.ankle_l_y, trag.ankle_l_z, 'LineWidth', 3, 'Color', color_ankle_l);
hold on;
plot3(trag.ankle_r_x, trag.ankle_r_y, trag.ankle_r_z, 'LineWidth', 3, 'Color', color_ankle_r);
plot3(trag.body_x, trag.body_y, trag.body_z, 'LineWidth', 3, 'Color', color_body);

% 绘制轨迹点在XY平面的投影
plot3(trag.ankle_l_x, trag.ankle_l_y, zeros(size(trag.ankle_l_z)), 'LineWidth', 2, 'Color', color_ankle_l_proj, 'LineStyle', '--');
plot3(trag.ankle_r_x, trag.ankle_r_y, zeros(size(trag.ankle_r_z)), 'LineWidth', 2, 'Color', color_ankle_r_proj, 'LineStyle', '--');
plot3(trag.body_x, trag.body_y, zeros(size(trag.body_z)), 'LineWidth', 2, 'Color', color_body_proj, 'LineStyle', '--');

% 设置坐标轴刻度宽度和字体大小
set(gca, 'LineWidth', 2, 'FontSize', 18);



% 设置图表标签和标题
xlabel('Forward Direction (m)','FontSize', 18);
ylabel('Side Direction (m)','FontSize', 18);
zlabel('Vertical Direction (m)','FontSize', 18);
grid on;
legend('Left Foot', 'Right Foot', 'Body', 'Projection of Left Foot', 'Projection of Right Foot', 'Projection of Body', 'Location', 'best','FontSize', 18);
view(3);
axis equal; % 等比例轴

% 设置整个图像的背景色为白色
set(gcf, 'Color', 'white');