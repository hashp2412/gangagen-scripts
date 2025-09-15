# Protein Data Processor

A containerized Python application that fetches protein data from the InterPro API for specified Pfam domains and stores them in Supabase.

## Features

- Processes 33 predefined Pfam domains
- Fetches protein data from InterPro API with pagination support
- Stores data in Supabase with duplicate handling
- Robust error handling and retry mechanisms
- Batch processing for optimal performance
- Comprehensive logging and statistics

## Prerequisites

- Docker and Docker Compose installed on your machine
- No Python dependencies needed on your host machine

## Quick Start

1. **Clone or download the project files to a directory**

2. **Run with Docker Compose (Recommended)**
   ```bash
   docker-compose up --build
   ```

3. **Or run with Docker directly**
   ```bash
   # Build the image
   docker build -t protein-processor .
   
   # Run the container
   docker run --name protein-processor protein-processor
   ```

## Project Structure

```
.
├── Dockerfile              # Container configuration
├── docker-compose.yml      # Docker Compose configuration
├── requirements.txt        # Python dependencies
├── protein_processor.py    # Main application script
└── README.md               # This file
```

## Configuration

The script is pre-configured with:
- **Supabase URL and API Key**: Already set in the script
- **Pfam Domains**: 33 predefined domains to process
- **API Settings**: InterPro API with proper rate limiting

To modify the Pfam domains or other settings, edit the `protein_processor.py` file.

## Output

The script will:
1. Test the Supabase connection
2. Process each Pfam domain sequentially
3. Display progress for each domain
4. Show summary statistics at the end
5. Handle errors gracefully and continue processing

## Monitoring

You can monitor the container logs in real-time:
```bash
docker-compose logs -f protein-processor
```

Or with Docker:
```bash
docker logs -f protein-processor
```

## Stopping the Process

To stop the running container:
```bash
# With Docker Compose
docker-compose down

# With Docker
docker stop protein-processor
```

## Customization

### Processing Subset of Domains
To process only specific domains, you can modify the `main()` function in `protein_processor.py` to call `process_domain_subset()` instead:

```python
# Process first 3 domains only
stats = process_domain_subset(0, 3)
```

### Environment Variables
You can override configuration using environment variables in the docker-compose.yml file:

```yaml
environment:
  - PYTHONUNBUFFERED=1
  - SUPABASE_URL=your_custom_url
  - SUPABASE_KEY=your_custom_key
```

## Troubleshooting

### Container won't start
- Ensure Docker is running
- Check that port 8080 isn't already in use
- Verify the Dockerfile syntax

### Script fails with connection errors
- Verify Supabase credentials are correct
- Check your internet connection
- Ensure the Supabase database table 'proteins' exists

### Out of memory errors
- Increase memory limits in docker-compose.yml
- Process domains in smaller batches

## Security Notes

- The Supabase API key is currently hardcoded in the script
- For production use, consider using environment variables for credentials
- The container runs as a non-root user for security

## Performance

- Processes ~200 proteins per API call
- Includes rate limiting (1-2 second delays between requests)
- Batch inserts every 50 proteins for optimal database performance
- Estimated runtime: 1-3 hours depending on data volume# gangagen-scripts
# gangagen-scripts
