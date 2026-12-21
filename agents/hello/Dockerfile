FROM alpine:3.18
RUN echo -e '#!/bin/sh\n\
echo "Hello, swarm! 🚀"\n\
sleep 5' > /run.sh && \
chmod +x /run.sh
CMD ["/run.sh"]