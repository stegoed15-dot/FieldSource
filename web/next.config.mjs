/** Static site: pages are built from the CSV files in ../data at build time. */
const nextConfig = {
  output: "export",
  images: { unoptimized: true },
};
export default nextConfig;
