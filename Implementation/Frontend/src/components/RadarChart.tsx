import React, { useEffect, useRef } from 'react';
import * as d3 from 'd3';

interface RadarData {
  axis: string;
  value: number;
}

interface RadarChartProps {
  data: RadarData[];
  width?: number;
  height?: number;
  color?: string;
}

const RadarChart: React.FC<RadarChartProps> = ({ 
  data, 
  width = 300, 
  height = 300, 
  color = "#4f46e5" 
}) => {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || data.length === 0) return;

    const margin = { top: 40, right: 60, bottom: 40, left: 60 };
    const chartWidth = width - margin.left - margin.right;
    const chartHeight = height - margin.top - margin.bottom;
    const radius = Math.min(chartWidth, chartHeight) / 2;

    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const g = svg.append("g")
      .attr("transform", `translate(${width / 2}, ${height / 2})`);

    const angleSlice = (Math.PI * 2) / data.length;
    const rScale = d3.scaleLinear()
      .range([0, radius])
      .domain([0, 5]);

    // Draw background circles
    const levels = 5;
    const axisGrid = g.append("g").attr("class", "axisWrapper");
    
    axisGrid.selectAll(".levels")
      .data(d3.range(1, levels + 1).reverse())
      .enter().append("circle")
      .attr("r", d => rScale(d))
      .style("fill", "#f0f0f0")
      .style("stroke", "#ccc")
      .style("fill-opacity", 0.3);

    // Draw axes
    const axis = axisGrid.selectAll(".axis")
      .data(data)
      .enter().append("g")
      .attr("class", "axis");

    axis.append("line")
      .attr("x1", 0)
      .attr("y1", 0)
      .attr("x2", (d, i) => rScale(5) * Math.cos(angleSlice * i - Math.PI / 2))
      .attr("y2", (d, i) => rScale(5) * Math.sin(angleSlice * i - Math.PI / 2))
      .style("stroke", "#999")
      .style("stroke-width", "1px");

    axis.append("text")
      .attr("class", "legend")
      .style("font-size", "10px")
      .attr("text-anchor", "middle")
      .attr("dy", "0.35em")
      .attr("x", (d, i) => rScale(5 * 1.2) * Math.cos(angleSlice * i - Math.PI / 2))
      .attr("y", (d, i) => rScale(5 * 1.1) * Math.sin(angleSlice * i - Math.PI / 2))
      .text(d => d.axis);

    // Draw Radar Path
    const radarLine = d3.lineRadial<RadarData>()
      .radius(d => rScale(d.value))
      .angle((d, i) => i * angleSlice)
      .curve(d3.curveLinearClosed);

    g.append("path")
      .datum(data)
      .attr("d", radarLine)
      .style("fill", color)
      .style("fill-opacity", 0.4)
      .style("stroke", color)
      .style("stroke-width", "2px");

    // Add points
    g.selectAll(".radarCircle")
      .data(data)
      .enter().append("circle")
      .attr("r", 4)
      .attr("cx", (d, i) => rScale(d.value) * Math.cos(angleSlice * i - Math.PI / 2))
      .attr("cy", (d, i) => rScale(d.value) * Math.sin(angleSlice * i - Math.PI / 2))
      .style("fill", color);

  }, [data, width, height, color]);

  return <svg ref={svgRef} width={width} height={height}></svg>;
};

export default RadarChart;
