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
  fontSize?: number;
}

const RadarChart: React.FC<RadarChartProps> = ({ 
  data, 
  width = 300, 
  height = 300, 
  color = "#4f46e5",
  fontSize
}) => {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || data.length === 0) return;

    // Calculate a proportional font size if not provided
    const dynamicFontSize = fontSize || Math.max(10, Math.floor(width / 30));

    // Tighter margins to allow a larger chart area
    // Increase margins slightly for larger charts to prevent label clipping
    const margin = { 
      top: width > 300 ? 40 : 25, 
      right: width > 300 ? 60 : 35, 
      bottom: width > 300 ? 40 : 25, 
      left: width > 300 ? 60 : 35 
    };
    const chartWidth = width - margin.left - margin.right;
    const chartHeight = height - margin.top - margin.bottom;
    const radius = Math.min(chartWidth, chartHeight) / 2;

    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    // Use viewBox for responsiveness
    svg.attr("viewBox", `0 0 ${width} ${height}`)
       .attr("preserveAspectRatio", "xMidYMid meet")
       .style("width", "100%")
       .style("height", "auto");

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
      .style("stroke", "#e5e7eb")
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
      .style("stroke", "#d1d5db")
      .style("stroke-width", "1px");

    // Improved dynamic legend placement
    axis.append("text")
      .attr("class", "legend")
      .style("font-size", `${dynamicFontSize}px`)
      .style("font-weight", "600")
      .style("fill", "#4b5563")
      .attr("text-anchor", "middle")
      .attr("dy", "0.35em")
      .attr("x", (d, i) => rScale(5 * 1.18) * Math.cos(angleSlice * i - Math.PI / 2))
      .attr("y", (d, i) => rScale(5 * 1.15) * Math.sin(angleSlice * i - Math.PI / 2))
      .text(d => d.axis);

    // Draw Radar Path
    const radarLine = d3.lineRadial<RadarData>()
      .radius(d => rScale(d.value))
      .angle((d, i) => i * angleSlice)
      .curve(d3.curveLinearClosed);

    // Area fill
    g.append("path")
      .datum(data)
      .attr("d", radarLine)
      .style("fill", color)
      .style("fill-opacity", 0.3)
      .style("stroke", color)
      .style("stroke-width", "3px")
      .style("filter", "drop-shadow(0px 2px 4px rgba(0,0,0,0.1))");

    // Add interactive points
    g.selectAll(".radarCircle")
      .data(data)
      .enter().append("circle")
      .attr("r", Math.max(3, width / 60))
      .attr("cx", (d, i) => rScale(d.value) * Math.cos(angleSlice * i - Math.PI / 2))
      .attr("cy", (d, i) => rScale(d.value) * Math.sin(angleSlice * i - Math.PI / 2))
      .style("fill", "white")
      .style("stroke", color)
      .style("stroke-width", "2px");

  }, [data, width, height, color, fontSize]);

  return <svg ref={svgRef} className="max-w-full h-auto"></svg>;
};

export default RadarChart;
