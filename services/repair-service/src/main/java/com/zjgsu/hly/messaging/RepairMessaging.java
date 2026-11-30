package com.zjgsu.hly.messaging;
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.*;
@Configuration
public class RepairMessaging {
 public static final String EXCHANGE="community.repair.events",QUEUE="community.resident.repair-notifications",KEY="repair.created";
 @Bean DirectExchange repairExchange(){return new DirectExchange(EXCHANGE,true,false);}
 @Bean Queue repairNotificationQueue(){return QueueBuilder.durable(QUEUE).deadLetterExchange("community.repair.dead").deadLetterRoutingKey(KEY).build();}
 @Bean Binding repairBinding(@org.springframework.beans.factory.annotation.Qualifier("repairNotificationQueue") Queue repairNotificationQueue,@org.springframework.beans.factory.annotation.Qualifier("repairExchange") DirectExchange repairExchange){return BindingBuilder.bind(repairNotificationQueue).to(repairExchange).with(KEY);}
 @Bean DirectExchange repairDeadExchange(){return new DirectExchange("community.repair.dead",true,false);}
 @Bean Queue repairDeadQueue(){return new Queue("community.resident.repair-notifications.dead",true);}
 @Bean Binding repairDeadBinding(@org.springframework.beans.factory.annotation.Qualifier("repairDeadQueue") Queue repairDeadQueue,@org.springframework.beans.factory.annotation.Qualifier("repairDeadExchange") DirectExchange repairDeadExchange){return BindingBuilder.bind(repairDeadQueue).to(repairDeadExchange).with(KEY);}
}
